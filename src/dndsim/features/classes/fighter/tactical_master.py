"""Tactical Master (XPHB 92)."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.features.params import Param
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Mastery

__all__ = ["TacticalMaster"]


class TacticalMaster(Feature):
    """Push, Sap or Slow for the weapon's own mastery property on one attack.
    What the property does is `mastery.push`'s, `mastery.sap`'s or
    `mastery.slow`'s, which a build names too."""

    __slots__ = ()

    ID = "fighter.tactical_master"
    CLASS = "Fighter"
    LEVEL = 9
    PARAMS = (Param("mastery", "the property to use", options=("push", "sap", "slow")),)
    SOURCE_REF = (
        "XPHB 92, 214",
        "When you attack with a weapon whose mastery property you can use, you can "
        "replace that property with the Push, Sap, or Slow property for that attack. "
        "Push. If you hit a creature with this weapon, you can push the creature up "
        "to 10 feet straight away from yourself if it is Large or smaller. Sap. If "
        "you hit a creature with this weapon, that creature has Disadvantage on its "
        "next attack roll before the start of your next turn. Slow. If you hit a "
        "creature with this weapon and deal damage to it, you can reduce its Speed by "
        "10 feet until the start of your next turn. If the creature is hit more than "
        "once by weapons that have this property, the Speed reduction doesn't exceed "
        "10 feet.",
    )
    # No profile: the three properties are their own features', which declare them.
    EXPECTATION = {
        # Sap's, on a weapon without it. Of the foe's attacks on the owner, two a
        # turn, the first has Disadvantage.
        "foe_hit": lambda at: _foe_hit(at) - _hit(at) * _lost(at) / 2,
        # The hits it turns, and the second dice of 1/20 - 1/400 Critical Hits.
        "taken": lambda at: (
            -_hit(at)
            * (
                _lost(at) * (3.5 * at.foe_dice + at.foe_flat)
                + 3.5 * at.foe_dice * 19 / 400
            )
        ),
    }

    @hook("on_declare_attack", gate=ID)
    def replace(self, ctx: AttackDeclaredContext) -> R:
        """Swaps the property, except the Nick that makes this attack part of the
        Attack action."""
        chosen, weapon = Mastery(ctx.choices["mastery"]), ctx.weapon
        if weapon is None or weapon.mastery in (None, chosen):
            return R.SKIPPED
        if not uses(self.creature, ctx, weapon.mastery):
            return R.SKIPPED
        if ctx.light and ctx.attack_action:
            return R.SKIPPED
        ctx.swap_mastery(chosen)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _foe_hit(at: Any) -> float:
    return float(21 - at.own_ac + at.foe_to_hit) / 20


def _lost(at: Any) -> float:
    """What Disadvantage takes from an attack's chance to hit: h - h * h."""
    return _foe_hit(at) * (1 - _foe_hit(at))
