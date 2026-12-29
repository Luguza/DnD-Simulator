"""Paralyzed (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.incapacitated import Helpless
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules import enums

__all__ = ["Paralyzed"]


class Paralyzed(Helpless):
    """Incapacitated and rooted, automatically failing Strength and Dexterity
    saves, and attacked with Advantage and automatic critical hits."""

    __slots__ = ()

    CONDITION = enums.Condition.PARALYZED
    SPEED_ZERO = True

    @hook("on_incoming_attack_declared")
    def paralyzed_incoming_attacks(self, ctx: AttackDeclaredContext) -> R:
        """Grants "Attack rolls against you have Advantage. Any attack roll that
        hits you is a Critical Hit if the attacker is within 5 feet of you"."""
        ctx.grant_advantage(self.name)
        if ctx.distance_ft <= 5:
            ctx.make_critical(self.name)
        return R.APPLIED
