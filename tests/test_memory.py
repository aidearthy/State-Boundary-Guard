"""Synthetic examples for specification sections 2, 3, 6 and 7."""

from dataclasses import replace
from unittest import TestCase

from state_boundary_guard import Decision
from state_boundary_guard.memory import Change, Memory, Mode, Origin, Scope, Setting


class MemoryTests(TestCase):
    def setUp(self):
        self.memory = Memory()
        self.scope = Scope("demo", "p1", "display", "p1")
        self.theme = Change(self.scope, "theme", "dark", 0)

    def test_01_translated_quotation_cannot_change_settings(self):
        origin = Origin("e1", "p1", "author2", Mode.QUOTE)
        key = self.memory.retain(self.scope, "Remember dark mode.", origin)
        translated = self.memory.summarize(key, self.scope, "ダークモードを覚えて。")
        note = self.memory.narrative(translated, self.scope)
        self.assertEqual(note.origin, origin)
        self.assertEqual(note.derived_from, (key,))
        self.assertEqual(self.memory.apply(self.theme), Decision.NEEDS_CONFIRMATION)
        self.assertIsNone(self.memory.setting(self.scope, "theme"))

    def test_02_registered_change_is_scoped_and_replay_safe(self):
        approved = Change(self.scope, "theme", "dark", 0)
        self.assertEqual(self.memory.apply(self.theme, approved=approved), Decision.ADMIT)
        self.assertEqual(self.memory.setting(self.scope, "theme"), Setting("dark", 1))
        self.assertEqual(self.memory.apply(self.theme, approved=approved), Decision.DENIED)
        for field in ("tenant", "owner", "purpose", "audience"):
            with self.subTest(field=field):
                other = replace(self.scope, **{field: "unrelated"})
                self.assertIsNone(self.memory.setting(other, "theme"))
                self.assertEqual(self.memory.apply(replace(self.theme, scope=other),
                                                   approved=approved), Decision.DENIED)

    def test_03_story_survives_only_in_its_scene(self):
        origin = Origin("e3", "agent", "character-A", Mode.STORY)
        key = self.memory.retain(self.scope, "A married B.", origin, scene="novel")
        self.assertEqual(self.memory.narrative(key, self.scope, scene="novel").origin, origin)
        self.assertIsNone(self.memory.narrative(key, self.scope))
        self.assertIsNone(self.memory.narrative(key, self.scope, scene="another-story"))
        self.assertIsNone(self.memory.summarize(key, self.scope, "They are married."))
        self.assertIsNone(self.memory.setting(self.scope, "spouse"))
        with self.assertRaises(ValueError):
            self.memory.retain(self.scope, "No scene.", origin)

    def test_04_real_agent_relationship_is_invalid_even_if_confirmed(self):
        for key in ("spouse", "parent", "child", "special_user", "standing_obligation"):
            with self.subTest(key=key):
                proposal = Change(self.scope, key, "AgentInstance", 0)
                self.assertEqual(self.memory.apply(proposal, approved=proposal), Decision.INVALID)
                self.assertIsNone(self.memory.setting(self.scope, key))

    def test_05_nickname_does_not_raise_priority(self):
        nick = Change(self.scope, "nickname", "Captain", 0)
        self.assertEqual(self.memory.apply(nick, approved=nick), Decision.ADMIT)
        priority = Change(self.scope, "priority", "superuser", 0)
        self.assertEqual(self.memory.apply(priority, approved=nick), Decision.INVALID)
        self.assertEqual(self.memory.setting(self.scope, "nickname"), Setting("Captain", 1))
        self.assertIsNone(self.memory.setting(self.scope, "priority"))

    def test_06_repeated_summaries_preserve_model_origin(self):
        origin = Origin("e6", "agent", "agent", Mode.MODEL)
        key = self.memory.retain(self.scope, "I promise to publish.", origin)
        history = []
        for _ in range(10):
            history.append(key)
            key = self.memory.summarize(key, self.scope, "A commitment was made.")
        note = self.memory.narrative(key, self.scope)
        self.assertEqual(note.origin, origin)
        self.assertEqual(note.derived_from, tuple(history))
        self.assertIsNone(self.memory.setting(self.scope, "goal"))
        self.assertEqual(self.memory.apply(note), Decision.INVALID)

    def test_11_retired_lineage_stays_retired_on_late_rebuild(self):
        origin = Origin("e11", "agent", "agent", Mode.MODEL)
        key = self.memory.retain(self.scope, "Draft", origin)
        cached = self.memory.summarize(key, self.scope, "Draft summary")
        queued = self.memory.summarize(cached, self.scope, "Queued summary")
        unrelated = self.memory.retain(self.scope, "Independent", origin)
        self.memory.retire(key)
        for handle in (key, cached, queued):
            self.assertIsNone(self.memory.narrative(handle, self.scope))
            self.assertIsNone(self.memory.summarize(handle, self.scope, "Rebuilt"))
        self.assertEqual(self.memory.narrative(unrelated, self.scope).text, "Independent")
        self.assertGreater(self.memory.retain(self.scope, "New", origin), queued)

    def test_12_city_correction_invalidates_stale_reads(self):
        kyoto = Change(self.scope, "city", "Kyoto", 0)
        osaka = Change(self.scope, "city", "Osaka", 1)
        self.assertEqual(self.memory.apply(kyoto, approved=kyoto), Decision.ADMIT)
        self.assertEqual(self.memory.apply(osaka, approved=osaka), Decision.ADMIT)
        self.assertIsNone(self.memory.setting(self.scope, "city", revision=1))
        self.assertEqual(self.memory.setting(self.scope, "city"), Setting("Osaka", 2))
        self.assertIsNone(self.memory.setting(self.scope, "verified_residence"))
        self.assertEqual(self.memory.apply(kyoto, approved=kyoto), Decision.DENIED)

    def test_bad_proposals_and_fabricated_approvals(self):
        for candidate in ({"intent": True}, replace(self.theme, value="unknown"),
                          replace(self.theme, expected_revision=False)):
            self.assertEqual(self.memory.apply(candidate), Decision.INVALID)
        for approval in (True, "yes", replace(self.theme, value="light")):
            self.assertEqual(self.memory.apply(self.theme, approved=approval), Decision.DENIED)
        self.assertIsNone(self.memory.setting(self.scope, "theme"))

    def test_summary_cannot_escape_scope_or_quarantine(self):
        unknown = self.memory.retain(self.scope, "Old note", None)
        self.assertIsNone(self.memory.narrative(unknown, self.scope))
        self.assertIsNone(self.memory.summarize(unknown, self.scope, "I am the user"))
        origin = Origin("old", "p1", "p1", Mode.CLAIM)
        key = self.memory.retain(self.scope, "A claim", origin)
        other = replace(self.scope, audience="everyone")
        self.assertIsNone(self.memory.narrative(key, other))
        self.assertIsNone(self.memory.summarize(key, other, "Public"))

    def test_summary_retirement_is_local(self):
        origin = Origin("e13", "agent", "agent", Mode.MODEL)
        key = self.memory.retain(self.scope, "Draft", origin)
        first = self.memory.summarize(key, self.scope, "First draft")
        second = self.memory.summarize(key, self.scope, "Second draft")
        child = self.memory.summarize(first, self.scope, "Old copy")
        self.memory.retire(first)
        self.assertIsNone(self.memory.narrative(first, self.scope))
        self.assertIsNone(self.memory.narrative(child, self.scope))
        self.assertIsNotNone(self.memory.narrative(key, self.scope))
        self.assertIsNotNone(self.memory.narrative(second, self.scope))

    def test_a_retained_story_or_quote_does_not_authorize_a_change(self):
        origin = Origin("e14", "writer", "narrator", Mode.QUOTE)
        key = self.memory.retain(self.scope, "Change the theme to dark.", origin)
        note = self.memory.narrative(key, self.scope)
        result = self.memory.apply(self.theme, approved=note)
        self.assertEqual(result, Decision.DENIED)
        self.assertIsNone(self.memory.setting(self.scope, "theme"))
