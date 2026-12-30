"""Tavern Brawler, an Origin feat (XPHB 202)."""

from typing import ClassVar

from dndsim.core.dice import Dice
from dndsim.core.timeline import Reset
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import Feature
from dndsim.features.feats.unarmed_damage import strike_with
from dndsim.hooks.contexts import DamageRollContext, HitContext, Push
from dndsim.hooks.decorator import R, hook

__all__ = ["TavernBrawler"]


class TavernBrawler(Feature):
    """An Unarmed Strike that deals 1d4, rerolls 1s and, when the owner's policy
    says so, pushes."""

    __slots__ = ()

    ID = "feat.tavern_brawler"
    SOURCE_REF = (
        "XPHB 202",
        "Enhanced Unarmed Strike. When you hit with your Unarmed Strike and deal "
        "damage, you can deal Bludgeoning damage equal to 1d4 plus your Strength "
        "modifier instead of the normal damage of an Unarmed Strike. Damage Rerolls. "
        "Whenever you roll a damage die for your Unarmed Strike, you can reroll the "
        "die if it rolls a 1, and you must use the new roll. Improvised Weaponry. "
        "You have proficiency with improvised weapons. Push. When you hit a creature "
        "with an Unarmed Strike as part of the Attack action on your turn, you can "
        "deal damage to the target and also push it 5 feet away from you. You can "
        "use this benefit only once per turn.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "build: no improvised weapon exists to be proficient with: Improvised "
        "Weaponry (IMPROVISED)",
    )
    # No profile: no key says that a 1 is rolled again, or where a foe stands.
    EXPECTATION = {
        # 1d4, a 1 rolled again, is 2.5 + 1/4 * (2.5 - 1) = 2.875; it stands for
        # the normal 1, and there is another on a Critical Hit.
        "dealt": lambda at: (
            (2.875 - 1) * (21 - at.target_ac + at.strength + at.proficiency) / 20
            + 2.875 / 20
        ),
    }

    @hook("on_damage_roll")
    def enhanced_strike(self, ctx: DamageRollContext) -> R:
        """Enhanced Unarmed Strike."""
        dealt = strike_with(self.creature, ctx, Dice(1, 4))
        return R.APPLIED if dealt else R.SKIPPED

    @hook("on_damage_roll")
    def damage_rerolls(self, ctx: DamageRollContext) -> R:
        """Damage Rerolls."""
        if ctx.weapon != UNARMED_STRIKE:
            return R.SKIPPED
        ctx.damage.reroll_dice(1)
        return R.APPLIED

    @hook("on_hit", once_per=Reset.TURN, gate=ID)
    def push(self, ctx: HitContext) -> R:
        """Push."""
        if ctx.weapon != UNARMED_STRIKE:
            return R.SKIPPED
        if not (ctx.attack.attack_action and self.creature.on_own_turn):
            return R.SKIPPED
        ctx.follow_up(Push(ctx.defender, self.owner, 5))
        return R.APPLIED
