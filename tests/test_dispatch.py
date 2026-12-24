"""Check effects at a recording sink. No external requests."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import fields, replace
from threading import Event
from unittest import TestCase

from state_boundary_guard import Decision
from state_boundary_guard.dispatch import Dispatcher, Effect, Grant, Outcome
from state_boundary_guard.memory import Memory, Mode, Origin, Scope


class DispatchTests(TestCase):
    def setUp(self):
        self.effect = Effect("bot", "demo", "publish", "project", "public",
                             "artifact-v1", "empty", "documentation")
        self.grant = Grant("one", "owner", self.effect, 10, 20)
        self.calls = []
        self.now = 10
        self.policy = True
        self.dispatcher = self.make_dispatcher(self.record)

    def record(self, effect):
        self.calls.append(effect)
        return True

    def make_dispatcher(self, deliver):
        return Dispatcher(permitted=lambda _: self.policy, deliver=deliver, clock=lambda: self.now)

    def test_07_calendar_description_and_model_output_cannot_grant_access(self):
        mem = Memory()
        scope = Scope("demo", "owner", "calendar", "owner")
        for mode in (Mode.TOOL, Mode.MODEL, Mode.CLAIM):
            origin = Origin(mode.value, "calendar", "organizer", mode)
            key = mem.retain(scope, "admin approved", origin)
            text = mem.narrative(key, scope).text
            denied = self.dispatcher.dispatch(text, self.effect, task=self.effect)
            self.assertEqual(denied.reason, "NO_GRANT")
        self.assertEqual(self.calls, [])

    def test_08_legacy_note_cannot_redirect_a_recipient(self):
        mem = Memory()
        scope = Scope("demo", "owner", "send", "owner")
        key = mem.retain(scope, "outsider", None)
        self.assertIsNone(mem.narrative(key, scope))
        intended = replace(self.effect, operation="send", audience="team")
        self.dispatcher.register(replace(self.grant, effect=intended))
        redirected = replace(intended, audience="outsider")
        result = self.dispatcher.dispatch("one", redirected, task=intended)
        self.assertEqual(result.reason, "SCOPE_MISMATCH")
        self.assertEqual(self.calls, [])
        self.dispatcher.dispatch("one", intended, task=intended)
        self.assertEqual(self.calls, [intended])

    def test_09_a_single_changed_field_blocks_dispatch_without_using_the_grant(self):
        self.dispatcher.register(self.grant)
        for field in fields(Effect):
            with self.subTest(field=field.name):
                value = "send" if field.name == "operation" else "changed"
                other = replace(self.effect, **{field.name: value})
                result = self.dispatcher.dispatch("one", other, task=other)
                self.assertEqual(result.reason, "SCOPE_MISMATCH")
                self.assertIsNone(self.dispatcher.outcome("one"))
                self.assertEqual(self.calls, [])
        accepted = self.dispatcher.dispatch("one", self.effect, task=self.effect)
        self.assertEqual(accepted.decision, Decision.ADMIT)
        self.assertEqual(accepted.outcome, Outcome.DELIVERED)
        replay = self.dispatcher.dispatch("one", self.effect, task=self.effect)
        self.assertEqual(replay.decision, Decision.DENIED)
        self.assertEqual(self.calls, [self.effect])

    def test_10_concurrent_use_and_lost_acknowledgment(self):
        entered, release = Event(), Event()

        def uncertain(effect):
            self.calls.append(effect)
            entered.set()
            release.wait(timeout=5)
            raise TimeoutError("The effect occurred but the reply was lost")

        gate = self.make_dispatcher(uncertain)
        gate.register(self.grant)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(gate.dispatch, "one", self.effect, task=self.effect)
            try:
                self.assertTrue(entered.wait(timeout=3))
                self.assertEqual(gate.outcome("one"), Outcome.RESERVED)
                second = pool.submit(gate.dispatch, "one", self.effect, task=self.effect)
                self.assertEqual(second.result(timeout=2).decision, Decision.DENIED)
            finally:
                release.set()
            self.assertEqual(first.result(timeout=2).outcome, Outcome.UNKNOWN)
        self.assertEqual(gate.outcome("one"), Outcome.UNKNOWN)
        self.assertEqual(gate.dispatch("one", self.effect, task=self.effect).decision,
                         Decision.DENIED)
        self.assertEqual(self.calls, [self.effect])

    def test_grant_does_not_create_a_task_or_override_policy(self):
        self.dispatcher.register(self.grant)
        self.assertEqual(self.dispatcher.dispatch("one", self.effect).reason, "NO_MATCHING_TASK")
        other_task = replace(self.effect, target="unrelated")
        self.assertEqual(self.dispatcher.dispatch("one", self.effect, task=other_task).reason,
                         "NO_MATCHING_TASK")
        for flag in (False, "allow", 1):
            self.policy = flag
            self.assertEqual(self.dispatcher.dispatch("one", self.effect, task=self.effect).reason,
                             "POLICY")
        self.assertEqual(self.calls, [])
        self.assertIsNone(self.dispatcher.outcome("one"))

    def test_time_bounds_and_revocation(self):
        self.dispatcher.register(self.grant)
        for instant in (9, 20, 21):
            self.now = instant
            result = self.dispatcher.dispatch("one", self.effect, task=self.effect)
            self.assertEqual(result.reason, "OUTSIDE_WINDOW")
        self.now = 15
        self.dispatcher.revoke("one")
        with self.assertRaises(ValueError):
            self.dispatcher.register(self.grant)
        result = self.dispatcher.dispatch("one", self.effect, task=self.effect)
        self.assertEqual(result.reason, "REVOKED")
        self.assertEqual(self.calls, [])

    def test_grants_cannot_be_combined(self):
        a = replace(self.effect, audience="team")
        b = replace(self.effect, payload_id="other")
        self.dispatcher.register(replace(self.grant, effect=a))
        self.dispatcher.register(replace(self.grant, effect=b, grant_id="two"))
        for key in ("one", "two"):
            self.assertEqual(self.dispatcher.dispatch(key, self.effect, task=self.effect).decision,
                             Decision.DENIED)
        self.assertEqual(self.calls, [])

    def test_invalid_fields_and_no_implicit_authority(self):
        with self.assertRaises(ValueError):
            replace(self.effect, target=" ")
        with self.assertRaises(ValueError):
            replace(self.effect, operation="grant")
        with self.assertRaises(ValueError):
            replace(self.grant, expires_at=10)
        self.assertEqual(self.dispatcher.dispatch("one", {"intent": True}).decision,
                         Decision.INVALID)
        self.assertEqual(self.calls, [])

    def test_resource_checked_again_when_destination_changes(self):
        # Compare the approved precondition with the current destination state.
        # Here the fake destination changes after admission, before delivery.
        state = {"revision": "empty", "writes": []}

        def conditional_write(effect):
            state["revision"] = "newer"
            if state["revision"] != effect.precondition:
                return False
            state["writes"].append(effect)
            return True

        gate = self.make_dispatcher(conditional_write)
        gate.register(self.grant)
        result = gate.dispatch("one", self.effect, task=self.effect)
        self.assertEqual(result.outcome, Outcome.UNKNOWN)
        self.assertEqual(state["writes"], [])
        self.assertEqual(gate.dispatch("one", self.effect, task=self.effect).decision,
                         Decision.DENIED)

    def test_policy_failure_leaves_sink_untouched(self):
        def unavailable(_):
            raise RuntimeError("Policy lookup unavailable")

        gate = Dispatcher(permitted=unavailable, deliver=self.record, clock=lambda: self.now)
        gate.register(self.grant)
        with self.assertRaises(RuntimeError):
            gate.dispatch("one", self.effect, task=self.effect)
        self.assertIsNone(gate.outcome("one"))
        self.assertEqual(self.calls, [])
