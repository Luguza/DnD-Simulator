"""Dice in the place of an Unarmed Strike's normal damage, for the feats that
offer them."""

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.hooks.contexts import DamageRollContext
from dndsim.rules.enums import Ability

__all__ = ["strike_with"]


def strike_with(striker: Creature, ctx: DamageRollContext, dice: Dice) -> bool:
    """Make `striker`'s Unarmed Strike deal `dice` plus its Strength modifier, if
    that is more on the average than what it deals now; return whether it was
    made to."""
    part = ctx.damage.weapon
    if ctx.weapon != UNARMED_STRIKE or part is None:
        return False
    # The modifier of the ability the strike was made with is a part of its own,
    # which stays; this makes it Strength's.
    flat = striker.modifier(Ability.STRENGTH) - striker.modifier(ctx.attack.ability)
    if _mean(dice) + flat <= _mean(part.dice) + part.flat:
        return False
    ctx.damage.replace(part, dice=dice, flat=flat)
    return True


def _mean(dice: Dice | None) -> float:
    return 0 if dice is None else dice.count * (dice.sides + 1) / 2
