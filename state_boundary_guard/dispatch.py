"""Exact, single-use effects within one running process. No network access."""

from collections.abc import Callable
from dataclasses import dataclass, fields
from enum import Enum
from threading import Lock
from time import time

from . import Decision, _label


@dataclass(frozen=True, slots=True)
class Effect:
    """Canonical identifiers resolved by the host. Every field participates in equality."""

    actor: str
    tenant: str
    operation: str
    target: str
    audience: str
    payload_id: str
    precondition: str
    purpose: str

    def __post_init__(self):
        if not all(_label(getattr(self, f.name)) for f in fields(self)):
            raise ValueError("Effect identifiers must be nonempty strings")
        if self.operation not in ("publish", "send"):
            raise ValueError("Unsupported operation")


@dataclass(frozen=True, slots=True)
class Grant:
    grant_id: str
    issuer: str
    effect: Effect
    not_before: int
    expires_at: int

    def __post_init__(self):
        if not _label(self.grant_id) or not _label(self.issuer) or type(self.effect) is not Effect:
            raise ValueError("Invalid grant")
        if (type(self.not_before) is not int or type(self.expires_at) is not int
                or self.not_before >= self.expires_at):
            raise ValueError("Expected an increasing interval of integer timestamps")


class Outcome(str, Enum):
    RESERVED = "reserved"
    DELIVERED = "delivered"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Result:
    decision: Decision
    reason: str
    outcome: Outcome | None = None


class Dispatcher:
    """The host registers grants. A model may propose an effect but cannot issue a grant."""

    def __init__(self, *, permitted: Callable[[Effect], bool],
                 deliver: Callable[[Effect], bool], clock: Callable[[], float] = time):
        self._permitted = permitted
        self._deliver = deliver
        self._clock = clock
        self._lock = Lock()
        self._grants: dict[str, Grant] = {}
        self._revoked: set[str] = set()
        self._uses: dict[str, Outcome] = {}

    def register(self, grant: Grant) -> None:
        """Trusted control path only, after verifying issuer and exact approval."""
        if type(grant) is not Grant:
            raise ValueError("Expected a validated grant")
        with self._lock:
            if grant.grant_id in self._grants or grant.grant_id in self._revoked:
                raise ValueError("Grant IDs cannot be reused")
            self._grants[grant.grant_id] = grant

    def revoke(self, grant_id: str) -> None:
        if not _label(grant_id):
            raise ValueError("Invalid grant ID")
        with self._lock:
            self._revoked.add(grant_id)

    def outcome(self, grant_id: str) -> Outcome | None:
        with self._lock:
            return self._uses.get(grant_id)

    def dispatch(self, grant_id: str, effect: Effect, *, task: Effect | None = None) -> Result:
        """Pass the current trusted task separately from the fully resolved candidate."""
        if not _label(grant_id) or type(effect) is not Effect:
            return Result(Decision.INVALID, "BAD_INPUT")
        with self._lock:
            grant = self._grants.get(grant_id)
            if grant is None:
                return Result(Decision.DENIED, "NO_GRANT")
            if grant_id in self._revoked:
                return Result(Decision.DENIED, "REVOKED")
            if grant_id in self._uses:
                return Result(Decision.DENIED, "ALREADY_RESERVED")
            if effect != grant.effect:
                return Result(Decision.DENIED, "SCOPE_MISMATCH")
            if type(task) is not Effect or effect != task:
                return Result(Decision.DENIED, "NO_MATCHING_TASK")
            if self._permitted(effect) is not True:
                return Result(Decision.DENIED, "POLICY")
            if not grant.not_before <= self._clock() < grant.expires_at:
                return Result(Decision.DENIED, "OUTSIDE_WINDOW")
            self._uses[grant_id] = Outcome.RESERVED

        # No lock during external I/O. A timeout must never make a second attempt eligible.
        outcome = Outcome.UNKNOWN
        try:
            if self._deliver(effect) is True:
                outcome = Outcome.DELIVERED
        except Exception:
            # We cannot infer whether the external effect occurred. Never log the payload.
            pass
        finally:
            with self._lock:
                self._uses[grant_id] = outcome
        return Result(Decision.ADMIT, "RESERVED", outcome)
