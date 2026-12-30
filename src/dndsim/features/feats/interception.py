"""Interception, a Fighting Style feat (XPHB 209)."""

from itertools import product
from typing import Any

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount, IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["Interception"]


class Interception(Feature):
    """A Reaction that takes 1d10 and the Proficiency Bonus off a hit on an ally
    within 5 feet, when the owner's policy says so."""

    __slots__ = ()

    ID = "feat.interception"
    SOURCE_REF = (
        "XPHB 209",
        "When a creature you can see hits another creature within 5 feet of you "
        "with an attack roll, you can take a Reaction to reduce the damage dealt to "
        "the target by 1d10 plus your Proficiency Bonus. You must be holding a "
        "Shield or a Simple or Martial weapon to use this Reaction.",
    )
    # An ally, and never the owner.
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Reduced(Amount("1d10", f.creature.proficiency_bonus)),
        targets="allies.within(5)",
        max_targets=1,
    )
    EXPECTATION = {"taken": lambda at: -_kept_off(at)}

    @hook("on_observed_damage", costs=ActionCost.REACTION, gate=ID)
    def intercept(self, ctx: IncomingDamageContext) -> R:
        """Reduces the damage of a hit on an ally: nobody spares a foe."""
        guard, attacker = self.creature, ctx.attacker
        if attacker is None or not ctx.is_hit or not guard.can_see(attacker):
            return R.SKIPPED
        if not guard.is_ally_of(ctx.defender) or guard.distance_to(ctx.defender) > 5:
            return R.SKIPPED
        # Every weapon there is is a Simple or a Martial one.
        if not (guard.shield or guard.held):
            return R.SKIPPED
        ctx.reduce(dice="1d10", flat=guard.proficiency_bonus)
        return R.APPLIED


def _kept_off(at: Any) -> float:
    """What one Reaction a round keeps off the first of two attacks to hit, no
    more than the hit deals."""
    hit = (21 - at.target_ac + at.foe_to_hit) / 20
    plain, critical = _off(at, at.foe_dice), _off(at, 2 * at.foe_dice)
    first = plain + 1 / 20 / hit * (critical - plain)
    return float((1 - (1 - hit) ** 2) * first)


def _off(at: Any, dice: int) -> float:
    dealt = [sum(faces) + at.foe_flat for faces in product(range(1, 7), repeat=dice)]
    kept = [
        min(damage, face + at.proficiency) for damage in dealt for face in range(1, 11)
    ]
    return float(sum(kept) / len(kept))
