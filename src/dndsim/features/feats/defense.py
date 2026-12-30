"""Defense, a Fighting Style feat (XPHB 209)."""

from dataclasses import replace
from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.rules.constants import BASE_ARMOUR_CLASS

__all__ = ["Defense"]


class Defense(Feature):
    """+1 to the Armor Class of the armour its owner is wearing."""

    __slots__ = ()

    ID = "feat.defense"
    SOURCE_REF = (
        "XPHB 209",
        "While you're wearing Light, Medium, or Heavy armor, you gain a +1 bonus "
        "to Armor Class.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "worn armor is told by its Armor Class above 10, which natural armour "
        "shares, so a creature in natural armour gets the bonus too",
    )
    # No profile: the owner's Armor Class, which whoever would read one also
    # reads, has the bonus in it already.
    EXPECTATION = {
        "foe_hit": lambda at: (20 - at.own_ac + at.foe_to_hit) / 20,
        # Two attacks a round on the owner; Critical Hits are as many as before.
        "taken": lambda at: -2 / 20 * (3.5 * at.foe_dice + at.foe_flat),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        worn = owner.armour
        # Every armour starts above the 10 of wearing none.
        if worn.base_ac > BASE_ARMOUR_CLASS:
            owner.armour = replace(worn, base_ac=worn.base_ac + 1)
