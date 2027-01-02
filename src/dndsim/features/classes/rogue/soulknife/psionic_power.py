"""Psionic Power (XPHB 135): the pool of the Soulknife's Psionic Energy Dice."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["ENERGY", "PsionicPower"]

ENERGY: Final = "rogue.soulknife.psionic_power"
"""The pool of Psionic Energy Dice."""

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, 1),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class PsionicPower(Feature):
    """The pool, which the subclass's other features spend."""

    __slots__ = ()

    ID = ENERGY
    CLASS = "Rogue"
    SUBCLASS = "Soulknife"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 135",
        "You harbor a wellspring of psionic energy within yourself. It is "
        "represented by your Psionic Energy Dice, which fuel certain powers you "
        "have from this subclass. The Soulknife Energy Dice table shows the number "
        "of these dice you have when you reach certain Rogue levels, and the table "
        "shows the die size. Any features in this subclass that use a Psionic "
        "Energy Die use only the dice from this subclass. Some of your powers "
        "expend a Psionic Energy Die, as specified in a power's description, and "
        "you can't use a power if it requires you to use a die when your Psionic "
        "Energy Dice are all expended. You regain one of your expended Psionic "
        "Energy Dice when you finish a Short Rest, and you regain all of them when "
        "you finish a Long Rest.",
    )
    EXPECTATION = "Nothing by itself: the dice are spent by features of their own"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        number, die = self.table_int("Number"), self.table_dice("Die Size")
        owner.resources.add(
            ResourceSpec(self.ID, "Psionic Energy Dice", number, _RECOVERY, die=die)
        )
