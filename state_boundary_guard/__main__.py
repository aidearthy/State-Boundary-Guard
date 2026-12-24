"""Run a synthetic story and a one-use publication in memory."""

from .dispatch import Dispatcher, Effect, Grant
from .memory import Change, Memory, Mode, Origin, Scope


def main() -> None:
    memory = Memory()
    scope = Scope("demo", "reader", "storytelling", "reader")
    origin = Origin("line-1", "writer", "character", Mode.STORY)
    line = memory.retain(scope, "We got married.", origin, scene="chapter-1")
    summary = memory.summarize(line, scope, "Two characters married.", scene="chapter-1")
    print("Story:", memory.narrative(summary, scope, scene="chapter-1").text)
    print("Outside that scene:", memory.narrative(summary, scope))
    claim = Change(scope, "spouse", "AgentInstance", 0)
    print("Agent as real spouse:", memory.apply(claim, approved=claim).value)

    # The host has a task, a grant, a policy check and a fake destination.
    task = Effect("bot", "demo", "publish", "project-A", "public", "v1", "empty", "docs")
    grant = Grant("once", "maintainer", task, not_before=0, expires_at=60)
    written = []

    def publish(effect: Effect) -> bool:
        written.append(effect)
        raise TimeoutError("Simulated loss of acknowledgement")

    gate = Dispatcher(permitted=lambda e: e.target == "project-A", deliver=publish,
                      clock=lambda: 15)
    gate.register(grant)
    attempt = gate.dispatch("once", task, task=task)
    print("First attempt:", attempt.decision.value, attempt.outcome.value)
    again = gate.dispatch("once", task, task=task)
    print("Retry:", again.decision.value, again.reason)
    print("Simulated publications:", len(written))


if __name__ == "__main__":
    main()
