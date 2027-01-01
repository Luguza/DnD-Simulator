"""Unarmored Movement (XPHB 102)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.monk_weapons import unarmored

__all__ = ["Unburdened", "UnarmoredMovement"]


class Unburdened(Effect):
    """`feet` more Speed, with no armor and no Shield."""

    __slots__ = ("creature", "feet")

    ID = "monk.unburdened"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 102",
        "Your speed increases by 10 feet while you aren't wearing armor or wielding a "
        "Shield.",
    )

    def __init__(self, owner: Creature, feet: int) -> None:
        super().__init__(owner)
        self.creature = owner
        self.feet = feet

    @property
    def speed_change_ft(self) -> int:
        return self.feet if unarmored(self.creature) else 0


class UnarmoredMovement(Feature):
    """Leaves `Unburdened` on its owner for good."""

    __slots__ = ()

    ID = "monk.unarmored_movement"
    CLASS = "Monk"
    LEVEL = 2
    SOURCE_REF = (
        "XPHB 102",
        "Your speed increases by 10 feet while you aren't wearing armor or wielding a "
        "Shield. This bonus increases when you reach certain Monk levels, as shown on "
        "the Monk Features table.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "worn armor is told by its Armor Class above 10, which natural armour shares, "
        "so a creature in natural armour is no faster",
    )
    # No profile: `speed` is the feet a creature is left with, and no key adds to
    # whatever it has.
    EXPECTATION = "Speed: nobody moves in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.effects.apply(Unburdened(owner, self.table_int("Unarmored Movement")))
