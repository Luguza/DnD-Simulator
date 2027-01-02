"""What Sentinel's Halt leaves on a creature (XPHB 207)."""

from typing import ClassVar

from dndsim.creatures.effects import Effect

__all__ = ["Halted"]


class Halted(Effect):
    """A Speed of 0."""

    __slots__ = ()

    ID = "feat.sentinel.halted"
    SPEED_ZERO = True
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 207",
        "the creature's Speed becomes 0 for the rest of the current turn.",
    )
