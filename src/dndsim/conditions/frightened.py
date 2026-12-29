"""Frightened (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.base import SourcedCondition
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    AttackDeclaredContext,
    InitiativeContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules import enums

__all__ = ["Frightened"]


class Frightened(SourcedCondition):
    """Afraid of this effect's `caster`: Disadvantage while the owner can see
    it (`docs/questions.md` #47), and no approach, which `NO_APPROACH` declares
    (`docs/decisions.md` § w2c2)."""

    __slots__ = ()

    CONDITION = enums.Condition.FRIGHTENED
    NO_APPROACH = True

    def _in_sight(self) -> bool:
        caster = self.caster
        return caster is not None and self.owner.can_see(caster)

    @hook("on_declare_attack")
    def attacks(self, ctx: AttackDeclaredContext) -> R:
        """The attack half of "You have Disadvantage on ability checks and
        attack rolls while the source of fear is within line of sight"."""
        if not self._in_sight():
            return R.SKIPPED
        ctx.impose_disadvantage(self.name)
        return R.APPLIED

    @hook("on_ability_check")
    def ability_checks(self, ctx: AbilityCheckContext) -> R:
        """The check half of the same sentence."""
        if not self._in_sight():
            return R.SKIPPED
        ctx.impose_disadvantage(self.name)
        return R.APPLIED

    @hook("on_initiative_roll")
    def initiative_rolls(self, ctx: InitiativeContext) -> R:
        """The check half again, for Initiative, which is a Dexterity check."""
        if not self._in_sight():
            return R.SKIPPED
        ctx.impose_disadvantage(self.name)
        return R.APPLIED
