"""Unarmored Defense, the Barbarian's (XPHB 51)."""

from typing import Any, ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.rules.enums import Ability

__all__ = ["UnarmoredDefense"]


class UnarmoredDefense(Feature):
    """Constitution in the Armor Class of an owner that wears no armour; worn
    and natural armour stay as they are."""

    __slots__ = ()

    ID = "barbarian.unarmored_defense"
    CLASS = "Barbarian"
    SOURCE_REF = (
        "XPHB 51",
        "While you aren't wearing any armor, your base Armor Class equals 10 plus "
        "your Dexterity and Constitution modifiers. You can use a Shield and still "
        "gain this benefit.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "natural armour counts as worn, so a creature in it keeps its number even "
        "where 10 plus the two modifiers is more",
    )
    # No profile: the owner's Armor Class, which whoever would read one also
    # reads, has it already.
    EXPECTATION = {
        "foe_hit": lambda at: _foe_hit(at, at.own_ac + at.constitution),
        # Two attacks a round on the owner; Critical Hits are as many as before.
        "taken": lambda at: (
            -2
            * (_foe_hit(at, at.own_ac) - _foe_hit(at, at.own_ac + at.constitution))
            * (3.5 * at.foe_dice + at.foe_flat)
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        if owner.armour == UNARMOURED:
            owner.armour = Armour.unarmoured(Ability.CONSTITUTION)


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20
