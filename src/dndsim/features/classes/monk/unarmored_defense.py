"""Unarmored Defense, the Monk's (XPHB 101)."""

from typing import Any, ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.monk_weapons import unarmored
from dndsim.rules.enums import Ability

__all__ = ["UnarmoredDefense"]


class UnarmoredDefense(Feature):
    """Wisdom in the Armor Class of an owner with no armor and no Shield; armor put
    on takes its place."""

    __slots__ = ()

    ID = "monk.unarmored_defense"
    CLASS = "Monk"
    SOURCE_REF = (
        "XPHB 101",
        "While you aren't wearing armor or wielding a Shield, your base Armor Class "
        "equals 10 plus your Dexterity and Wisdom modifiers.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "natural armour counts as worn, so a creature in it keeps its number even "
        "where 10 plus the two modifiers is more",
        "a Shield taken up in a fight would be added to it, and one laid down would "
        "not bring it back: no Command does either",
    )
    # No profile: the owner's Armor Class, which whoever would read one also
    # reads, has it already.
    EXPECTATION = {
        "foe_hit": lambda at: _foe_hit(at, at.own_ac + at.wisdom),
        # Two attacks a round on the owner; Critical Hits are as many as before.
        "taken": lambda at: (
            -2
            * (_foe_hit(at, at.own_ac) - _foe_hit(at, at.own_ac + at.wisdom))
            * (3.5 * at.foe_dice + at.foe_flat)
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        if unarmored(owner):
            owner.armour = Armour.unarmoured(Ability.WISDOM)


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20
