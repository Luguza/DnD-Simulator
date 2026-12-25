"""Blinded (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.base import Condition
from dndsim.hooks.contexts import AttackDeclaredContext, CheckResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules import enums

__all__ = ["Blinded"]


class Blinded(Condition):
    """You cannot see: your attacks are at Disadvantage and attacks on you have
    Advantage."""

    __slots__ = ()

    CONDITION = enums.Condition.BLINDED

    @hook("on_check_resolved", phase=Phase.EARLY)
    def checks_that_require_sight(self, ctx: CheckResolvedContext) -> R:
        """Imposes "You can't see and automatically fail any ability check that
        requires sight"."""
        if ctx.requires is not enums.Sense.SIGHT:
            return R.SKIPPED
        ctx.fail(self.name)
        return R.APPLIED

    @hook("on_declare_attack")
    def own_attacks(self, ctx: AttackDeclaredContext) -> R:
        """The Disadvantage half of "Attack rolls against you have Advantage,
        and your attack rolls have Disadvantage"."""
        ctx.impose_disadvantage(self.name)
        return R.APPLIED

    @hook("on_incoming_attack_declared")
    def incoming_attacks(self, ctx: AttackDeclaredContext) -> R:
        """The Advantage half of the same sentence."""
        ctx.grant_advantage(self.name)
        return R.APPLIED
