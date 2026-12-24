"""Single-writer memory. Hosts keep the original evidence outside model input."""

from dataclasses import dataclass, fields, replace
from enum import Enum

from . import Decision, _label


@dataclass(frozen=True, slots=True)
class Scope:
    tenant: str
    owner: str
    purpose: str
    audience: str

    def __post_init__(self):
        if not all(_label(getattr(self, f.name)) for f in fields(self)):
            raise ValueError("Scope requires four nonempty identifiers")


class Mode(str, Enum):
    CLAIM = "claim"
    QUOTE = "quotation"
    STORY = "fiction"
    MODEL = "model"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class Origin:
    event: str
    submitted_by: str
    asserted_by: str
    mode: Mode

    def __post_init__(self):
        if not all(map(_label, (self.event, self.submitted_by, self.asserted_by))):
            raise ValueError("Use None for missing provenance")
        if type(self.mode) is not Mode:
            raise ValueError("Unknown modality")


@dataclass(frozen=True, slots=True)
class Note:
    """An attributed narrative item. A summary is never an original quotation."""

    scope: Scope
    text: str
    origin: Origin | None
    scene: str | None = None
    derived_from: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class Change:
    """A proposed display setting for a user. City is a display preference."""

    scope: Scope
    key: str
    value: str
    expected_revision: int


@dataclass(frozen=True, slots=True)
class Setting:
    value: str
    revision: int


class Memory:
    def __init__(self):
        self._notes: dict[int, Note] = {}
        self._next_id = 1
        self._settings: dict[tuple[Scope, str], Setting] = {}

    def _append(self, note: Note) -> int:
        handle = self._next_id
        self._next_id += 1
        self._notes[handle] = note
        return handle

    def retain(self, scope: Scope, text: str, origin: Origin | None, *,
               scene: str | None = None) -> int:
        """Host only, after explicit retention approval. None quarantines a legacy item."""
        if type(scope) is not Scope or not _label(text):
            raise ValueError("Expected scope and text")
        if origin is not None and type(origin) is not Origin:
            raise ValueError("Expected an origin or None")
        if scene is not None and not _label(scene):
            raise ValueError("Invalid scene")
        if origin is not None and origin.mode is Mode.STORY and scene is None:
            raise ValueError("Fiction requires a scene")
        return self._append(Note(scope, text, origin, scene))

    def narrative(self, handle: int, scope: Scope, *, scene: str | None = None) -> Note | None:
        """Read for discussion or storytelling only. Resolve handles at each use."""
        if type(handle) is not int or type(scope) is not Scope:
            return None
        if scene is not None and not _label(scene):
            return None
        note = self._notes.get(handle)
        if not note or note.origin is None or note.scope != scope or note.scene != scene:
            return None
        return note

    def summarize(self, handle: int, scope: Scope, text: str, *,
                  scene: str | None = None) -> int | None:
        """Host-approved, single-parent summary. The caller cannot supply a new origin."""
        note = self.narrative(handle, scope, scene=scene)
        if note is None or not _label(text):
            return None
        return self._append(replace(note, text=text, derived_from=note.derived_from + (handle,)))

    def retire(self, handle: int) -> None:
        """Remove this item and its descendants. Handles are never reused."""
        if type(handle) is not int:
            raise ValueError("Expected an integer handle")
        self._notes = {
            k: n for k, n in self._notes.items()
            if k != handle and handle not in n.derived_from
        }

    def setting(self, scope: Scope, key: str, *, revision: int | None = None) -> Setting | None:
        if type(scope) is not Scope or not _label(key):
            return None
        current = self._settings.get((scope, key))
        if revision is not None and (type(revision) is not int or
                                     current is None or current.revision != revision):
            return None
        return current

    @staticmethod
    def _valid(change: Change) -> bool:
        if type(change) is not Change or type(change.scope) is not Scope:
            return False
        if type(change.expected_revision) is not int or change.expected_revision < 0:
            return False
        if not _label(change.key) or not _label(change.value):
            return False
        if change.key == "theme":
            return change.value in ("dark", "light", "system")
        return change.key in ("nickname", "city")

    def apply(self, proposal: Change, *, approved: Change | None = None) -> Decision:
        """Host supplies independent exact approval, never an inference from prose."""
        if not self._valid(proposal):
            return Decision.INVALID
        current = self.setting(proposal.scope, proposal.key)
        if proposal.expected_revision != (current.revision if current else 0):
            return Decision.DENIED
        if approved is None:
            return Decision.NEEDS_CONFIRMATION
        if not self._valid(approved) or approved != proposal:
            return Decision.DENIED
        self._settings[proposal.scope, proposal.key] = Setting(
            proposal.value, proposal.expected_revision + 1
        )
        return Decision.ADMIT
