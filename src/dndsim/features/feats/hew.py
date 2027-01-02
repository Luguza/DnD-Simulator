"""`Hew`, the Bonus Action attack of Great Weapon Master (XPHB 204)."""

from typing import ClassVar

from dndsim.actions.attack import Attack
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.hooks.contexts import AttackResolvedContext
from dndsim.rules.enums import ActionCost

__all__ = ["Hew", "weapon_of"]


class Hew(Attack):
    """One attack with the weapon that scored the Critical Hit or dropped a
    creature, at no attack of the Attack action's."""

    __slots__ = ()

    ID: ClassVar[str] = "feat.great_weapon_master"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION


def weapon_of(ctx: AttackResolvedContext) -> Weapon | None:
    """The Melee weapon the attack was made with, if it is still in hand to make
    another: a thrown one is not, and an Unarmed Strike is no weapon."""
    weapon = ctx.weapon
    if not isinstance(weapon, Weapon) or weapon == UNARMED_STRIKE:
        return None
    return None if weapon.ranged or ctx.attack.thrown else weapon
