"""Invisible (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.base import Condition
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    Effect,
    EffectContext,
    InitiativeContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules import enums

__all__ = ["Invisible"]


class Invisible(Condition):
    """Unseen: Advantage on Initiative; and, but for a creature that can see
    you, your attacks have Advantage, attacks on you have Disadvantage, and an
    effect that requires its target to be seen does not affect you."""

    __slots__ = ()

    CONDITION = enums.Condition.INVISIBLE

    def suppresses(self, other: Effect) -> bool:
        """An effect whose creator cannot see the owner: "You aren't affected
        by any effect that requires its target to be seen unless the effect's
        creator can somehow see you"."""
        caster = other.caster
        return (
            other.REQUIRES_SIGHT
            and caster is not None
            and not caster.can_see(self.owner)
        )

    @hook("on_initiative_roll")
    def surprise(self, ctx: InitiativeContext) -> R:
        """Grants "If you're Invisible when you roll Initiative, you have
        Advantage on the roll"."""
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_declare_attack")
    def own_attacks(self, ctx: AttackDeclaredContext) -> R:
        """The Advantage half of "Attack rolls against you have Disadvantage,
        and your attack rolls have Advantage. If a creature can somehow see
        you, you don't gain this benefit against that creature"."""
        if ctx.defender.can_see(self.owner):
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_incoming_attack_declared")
    def incoming_attacks(self, ctx: AttackDeclaredContext) -> R:
        """The Disadvantage half of the same two sentences."""
        if ctx.attacker.can_see(self.owner):
            return R.SKIPPED
        ctx.impose_disadvantage(self.name)
        return R.APPLIED

    @hook("on_effect_applied", phase=Phase.EARLY)
    def concealed(self, ctx: EffectContext) -> R:
        """Refuses such an effect when it arrives while Invisible is held."""
        if not self.suppresses(ctx.effect):
            return R.SKIPPED
        ctx.veto(self.name)
        return R.APPLIED
