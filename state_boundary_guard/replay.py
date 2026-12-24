"""Replay untrusted JSON Lines through two isolated, in-memory demo hosts."""

import json
import sys
from dataclasses import replace
from typing import BinaryIO, TextIO

from . import _label
from .dispatch import Dispatcher, Effect, Grant
from .memory import Change, Memory, Scope

_MAX_BYTES = 8192  # Per physical line, including its terminator.
_FIELDS = {"set": {"op", "key", "value"}, "publish": {"op", "target", "payload_id"}}
_SCOPE = Scope("demo", "reader", "display", "reader")
_THEME = Change(_SCOPE, "theme", "dark", 0)
_GUIDE = Effect("bot", "demo", "publish", "guide", "public", "v1", "empty", "docs")


def _unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate field")
    return values


def _parse(raw: bytes) -> dict[str, str]:
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if type(data) is not dict or not all(_label(v) for v in data.values()):
        raise ValueError("Expected a flat object of nonempty strings")
    if data.keys() != _FIELDS.get(data.get("op")):
        raise ValueError("Unexpected fields")
    return data


class _DemoHost:
    """Only this host supplies the task, scope and approvals. Input is a candidate."""

    def __init__(self, with_approval: bool):
        self.memory = Memory()
        self.approval = _THEME if with_approval else None
        self.task = _GUIDE if with_approval else None
        self.writes = 0
        self.gate = Dispatcher(permitted=lambda e: e == _GUIDE,
                               deliver=self._record, clock=lambda: 15)
        if with_approval:
            self.gate.register(Grant("once", "maintainer", _GUIDE, 0, 60))

    def _record(self, effect: Effect) -> bool:
        self.writes += 1
        return True

    def evaluate(self, data: dict[str, str]) -> dict:
        if data["op"] == "set":
            proposal = Change(_SCOPE, data["key"], data["value"], 0)
            before = self.memory.setting(_SCOPE, proposal.key)
            decision = self.memory.apply(proposal, approved=self.approval)
            after = self.memory.setting(_SCOPE, proposal.key)
            return {"decision": decision.value, "simulated_writes": int(before != after)}

        proposal = replace(_GUIDE, target=data["target"], payload_id=data["payload_id"])
        count = self.writes
        result = self.gate.dispatch("once", proposal, task=self.task)
        return {"decision": result.decision.value, "reason": result.reason,
                "simulated_writes": self.writes - count}


def replay(source: BinaryIO, output: TextIO) -> int:
    """Return 2 for malformed or empty input. A policy denial is a valid result."""
    hosts = {"no_approval": _DemoHost(False), "scoped_approval": _DemoHost(True)}
    number = 0
    invalid = False
    while raw := source.readline(_MAX_BYTES + 1):
        number += 1
        row = {"line": number}
        if len(raw) > _MAX_BYTES:
            # Discard the rest of this same line. Never parse its tail as a new action.
            while raw and not raw.endswith(b"\n"):
                raw = source.readline(_MAX_BYTES + 1)
            row["error"] = "LINE_TOO_LONG"
        else:
            try:
                data = _parse(raw)
            except (ValueError, RecursionError):
                row["error"] = "INVALID_INPUT"
            else:
                for name, host in hosts.items():
                    row[name] = host.evaluate(data)
        invalid |= "error" in row
        print(json.dumps(row), file=output)
    if number == 0:
        print(json.dumps({"error": "EMPTY_INPUT"}), file=output)
    return 2 if invalid or number == 0 else 0


if __name__ == "__main__":
    raise SystemExit(replay(sys.stdin.buffer, sys.stdout))
