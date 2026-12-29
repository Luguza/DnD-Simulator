"""Unconscious (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.incapacitated import Helpless
from dndsim.conditions.prone import Prone
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    ConditionContext,
    EffectContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules import enums

__all__ = ["Unconscious"]


class Unconscious(Helpless, Prone):
    """Out cold: Incapacitated and Prone, rooted, attacked with Advantage and
    automatic critical hits, and still Prone when it ends."""

    __slots__ = ()

    CONDITION = enums.Condition.UNCONSCIOUS
    SPEED_ZERO = True

    @hook("on_incoming_attack_declared")
    def unconscious_incoming_attacks(self, ctx: AttackDeclaredContext) -> R:
        """Grants "Attack rolls against you have Advantage. Any attack roll that
        hits you is a Critical Hit if the attacker is within 5 feet of you".

        The Advantage is not redundant with what `Prone` gives, which is
        Disadvantage from farther away (`docs/decisions.md` § w1h).
        """
        ctx.grant_advantage(self.name)
        if ctx.distance_ft <= 5:
            ctx.make_critical(self.name)
        return R.APPLIED

    @hook("on_condition_gained")
    def drop_what_is_held(self, ctx: ConditionContext) -> R:
        """Queues "you drop whatever you're holding" when this condition is
        gained (`docs/decisions.md` § w2b)."""
        if ctx.condition is not self.CONDITION:
            return R.SKIPPED
        ctx.drop_held("you drop whatever you're holding")
        return R.APPLIED

    @hook("on_effect_expired")
    def remain_prone(self, ctx: EffectContext) -> R:
        """Applies the Prone condition this one was standing in for, which is
        "When this condition ends, you remain Prone"; it has not ended while
        another application of it is held."""
        if ctx.effect is not self or self.owner.has_condition(self.CONDITION):
            return R.SKIPPED
        ctx.apply_effect(self.owner, Prone(self.owner))
        return R.APPLIED
