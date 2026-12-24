"""A small, in-process model of the State Boundary Guard specification."""

from enum import Enum


class Decision(str, Enum):
    ADMIT = "ADMIT"
    DENIED = "DENIED"
    INVALID = "INVALID"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"


def _label(value: object) -> bool:
    return type(value) is str and bool(value.strip())
