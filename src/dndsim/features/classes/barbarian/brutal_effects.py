"""What the effects of Brutal Strike leave on the creature hit (XPHB 53)."""

from typing import ClassVar

from dndsim.creatures.effects import Effect

__all__ = ["Hamstrung"]


class Hamstrung(Effect):
    """15 feet less Speed. A creature holds one, whoever hamstrung it, until the
    deadline of the most recent."""

    __slots__ = ()

    ID = "barbarian.hamstrung"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 53",
        "The target's Speed is reduced by 15 feet until the start of your next turn. "
        "A target can be affected by only one Hamstring Blow at a time—the most "
        "recent one.",
    )

    @property
    def speed_change_ft(self) -> int:
        return -15
