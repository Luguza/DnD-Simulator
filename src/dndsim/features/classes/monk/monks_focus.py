"""Monk's Focus (XPHB 101). `focus.py` is the pool's key and the save DC."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.focus import FOCUS
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["MonksFocus"]

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, ALL),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class MonksFocus(Feature):
    """The Focus Points, as many as the column of that name says."""

    __slots__ = ()

    ID = FOCUS
    CLASS = "Monk"
    LEVEL = 2
    SOURCE_REF = (
        "XPHB 101",
        "Your focus and martial training allow you to harness a well of extraordinary "
        "energy within yourself. This energy is represented by Focus Points. Your Monk "
        "level determines the number of points you have, as shown in the Focus Points "
        "column of the Monk Features table. You can expend these points to enhance or "
        "fuel certain Monk features. You start knowing three such features: Flurry of "
        "Blows, Patient Defense, and Step of the Wind, each of which is detailed "
        "below. When you expend a Focus Point, it is unavailable until you finish a "
        "Short or Long Rest, at the end of which you regain all your expended points. "
        "Some features that use Focus Points require your target to make a saving "
        "throw. The save DC equals 8 plus your Wisdom modifier and Proficiency Bonus.",
    )
    EXPECTATION = "Points that other features expend, which are measured themselves"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        points = self.table_int("Focus Points")
        owner.resources.add(ResourceSpec(FOCUS, "Focus Points", points, _RECOVERY))
