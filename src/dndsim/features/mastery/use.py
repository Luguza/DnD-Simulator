"""Whether an attack uses a mastery property (XPHB "Equipment" -> Mastery
Properties)."""

from dndsim.creatures.creature import Creature
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.rules.enums import Mastery

__all__ = ["uses"]


def uses(attacker: Creature, attack: AttackDeclaredContext, mastery: Mastery) -> bool:
    """Whether `attacker`'s `attack` has `mastery`, the weapon's own or one a
    feature swapped in or added, and is made with a weapon whose mastery
    `attacker` can use."""
    weapon = attack.weapon
    return (
        weapon is not None
        and weapon.name in attacker.stats.mastered_weapons
        and mastery in attack.masteries
    )
