"""The Focus Points and the save DC that the Monk's Focus features share
(XPHB 101)."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.engine.saves import save_dc
from dndsim.rules.enums import Ability

__all__ = ["FOCUS", "focus_dc", "has_point", "spend_point"]

FOCUS: Final = "monk.monks_focus"
"""The pool of Focus Points."""


def has_point(creature: Creature) -> bool:
    """Whether `creature` has a Focus Point left."""
    return creature.resources.can_spend(FOCUS)


def spend_point(creature: Creature) -> None:
    """Expend one of `creature`'s Focus Points."""
    creature.resources.spend(FOCUS)


def focus_dc(creature: Creature) -> int:
    """8 plus the Wisdom modifier and Proficiency Bonus of `creature`."""
    return save_dc(creature, Ability.WISDOM)
