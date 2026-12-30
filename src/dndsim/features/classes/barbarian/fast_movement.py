"""Fast Movement (XPHB 53). `fast.py` is the Speed."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.fast import Fast

__all__ = ["FastMovement"]


class FastMovement(Feature):
    """Leaves `Fast` on its owner for good."""

    __slots__ = ()

    ID = "barbarian.fast_movement"
    CLASS = "Barbarian"
    LEVEL = 5
    SOURCE_REF = (
        "XPHB 53",
        "Your speed increases by 10 feet while you aren't wearing Heavy armor.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "Heavy armor is read off the armour's shape, which natural armour "
        "shares, so a creature in natural armour is no faster either",
    )
    # No profile: `speed` is the feet a creature is left with, and no key adds
    # 10 to whatever it has.
    EXPECTATION = "Speed: nobody moves in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.effects.apply(Fast(owner))
