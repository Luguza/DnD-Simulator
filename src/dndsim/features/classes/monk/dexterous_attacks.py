"""Dexterous Attacks, a benefit of Martial Arts (XPHB 101)."""

from typing import Any

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.monk_weapons import fights_as_a_monk, is_monk_weapon

__all__ = ["DexterousAttacks"]


class DexterousAttacks(Feature):
    """Dexterity for Strength, where it is more, with an Unarmed Strike, its Grapple
    and Shove, and a Monk weapon."""

    __slots__ = ()

    ID = "monk.dexterous_attacks"
    CLASS = "Monk"
    SOURCE_REF = (
        "XPHB 101",
        "You can use your Dexterity modifier instead of your Strength modifier for the "
        "attack and damage rolls of your Unarmed Strikes and Monk weapons. In "
        "addition, when you use the Grapple or Shove option of your Unarmed Strike, "
        "you can use your Dexterity modifier instead of your Strength modifier to "
        "determine the save DC. Martial Arts. You gain the following benefits while "
        "you are unarmed or wielding only Monk weapons and you aren't wearing armor or "
        "wielding a Shield.",
    )
    # No profile: the owner's attacks, which whoever would read one also reads, are
    # made with Dexterity already.
    EXPECTATION = {
        "hit": lambda at: _hit(at, at.dexterity),
        # An Unarmed Strike, for 1 and the modifier.
        "dealt": lambda at: (
            _hit(at, at.dexterity) * (1 + at.dexterity)
            - _hit(at, at.strength) * (1 + at.strength)
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.dexterous_with = self._dexterous

    def _dexterous(self, weapon: Weapon) -> bool:
        if weapon != UNARMED_STRIKE and not is_monk_weapon(weapon):
            return False
        return fights_as_a_monk(self.creature)


def _hit(at: Any, modifier: int) -> float:
    return float(21 - at.target_ac + modifier + at.proficiency) / 20
