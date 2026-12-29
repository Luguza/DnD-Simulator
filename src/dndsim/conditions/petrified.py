"""Petrified (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.incapacitated import Helpless
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    Effect,
    EffectContext,
    IncomingDamageContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules import enums

__all__ = ["Petrified"]


class Petrified(Helpless):
    """Turned to stone: Incapacitated and rooted, attacked with Advantage,
    resistant to everything and immune to the Poisoned condition."""

    __slots__ = ()

    CONDITION = enums.Condition.PETRIFIED
    SPEED_ZERO = True

    def suppresses(self, other: Effect) -> bool:
        """The Poisoned condition: "You have Immunity to the Poisoned
        condition"."""
        return enums.Condition.POISONED in other.CONDITIONS

    @hook("on_incoming_attack_declared")
    def petrified_incoming_attacks(self, ctx: AttackDeclaredContext) -> R:
        """Grants "Attack rolls against you have Advantage"."""
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_incoming_damage")
    def resist_damage(self, ctx: IncomingDamageContext) -> R:
        """Resists every member of `DamageType` rather than only the ones this
        hit carries: "You have Resistance to all damage"."""
        for damage_type in enums.DamageType:
            ctx.add_resistance(damage_type)
        return R.APPLIED

    @hook("on_effect_applied", phase=Phase.EARLY)
    def poison_immunity(self, ctx: EffectContext) -> R:
        """Refuses the condition when it arrives while Petrified is held."""
        if not self.suppresses(ctx.effect):
            return R.SKIPPED
        ctx.veto(self.name)
        return R.APPLIED
