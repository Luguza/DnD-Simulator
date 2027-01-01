"""What a Monk weapon is, and when Martial Arts and the Unarmored features hold
(XPHB 101, 102)."""

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.rules.constants import BASE_ARMOUR_CLASS
from dndsim.rules.enums import WeaponProperty

__all__ = ["fights_as_a_monk", "is_monk_weapon", "unarmored"]


def is_monk_weapon(weapon: Weapon) -> bool:
    """Whether `weapon` is a Simple Melee weapon, or a Martial Melee one that is
    Light. An Unarmed Strike is neither."""
    if weapon.ranged or weapon == UNARMED_STRIKE:
        return False
    return not weapon.martial or weapon.has(WeaponProperty.LIGHT)


def unarmored(creature: Creature) -> bool:
    """Whether `creature` wears no armor and wields no Shield."""
    # Every armour starts above the 10 of wearing none, Unarmored Defense's too.
    return creature.armour.base_ac <= BASE_ARMOUR_CLASS and not creature.shield


def fights_as_a_monk(creature: Creature) -> bool:
    """Whether `creature` is unarmed or wields only Monk weapons, and is
    `unarmored()`: what the three benefits of Martial Arts ask."""
    return unarmored(creature) and all(
        weapon == UNARMED_STRIKE or is_monk_weapon(weapon) for weapon in creature.held
    )
