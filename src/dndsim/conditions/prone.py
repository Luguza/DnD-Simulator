"""Prone (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.base import Condition
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules import enums

__all__ = ["Prone"]


class Prone(Condition):
    """On the ground: your attacks are at Disadvantage, and an attack on you
    swings on how close the attacker is."""

    __slots__ = ()

    CONDITION = enums.Condition.PRONE
    CRAWLS = True

    @hook("on_declare_attack")
    def prone_own_attacks(self, ctx: AttackDeclaredContext) -> R:
        """Imposes "You have Disadvantage on attack rolls"."""
        ctx.impose_disadvantage(self.name)
        return R.APPLIED

    @hook("on_incoming_attack_declared")
    def prone_incoming_attacks(self, ctx: AttackDeclaredContext) -> R:
        """Gives "An attack roll against you has Advantage if the attacker is
        within 5 feet of you. Otherwise, that attack roll has Disadvantage"."""
        if ctx.distance_ft <= 5:
            ctx.grant_advantage(self.name)
        else:
            ctx.impose_disadvantage(self.name)
        return R.APPLIED
