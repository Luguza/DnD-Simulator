"""Charmed (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.base import SourcedCondition
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    CastSpellContext,
    ForcedSaveContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules import enums

__all__ = ["Charmed"]


class Charmed(SourcedCondition):
    """You cannot harm the charmer, who is this effect's `caster`."""

    __slots__ = ()

    CONDITION = enums.Condition.CHARMED
    APPROXIMATED = (
        "a magical effect that is no spell and deals no damage, as a magic "
        "item's can be, does not say it is magical and still reaches the charmer",
        "damage a handler asks for on its own, or after a save it had rolled at "
        "once, does not say whether the charmer was targeted and still lands",
    )

    @hook("on_declare_attack", phase=Phase.EARLY)
    def cant_harm_the_charmer(self, ctx: AttackDeclaredContext) -> R:
        """Refuses the attack half of "You can't attack the charmer or target
        the charmer with damaging abilities or magical effects"."""
        if ctx.defender is not self.caster:
            return R.SKIPPED
        ctx.veto(self.name)
        return R.APPLIED

    @hook("on_cast_spell", phase=Phase.EARLY)
    def cant_target_the_charmer(self, ctx: CastSpellContext) -> R:
        """The other half of the same sentence: takes the charmer out of a
        spell, which its other targets still get (`docs/questions.md` #53)."""
        charmer = self.caster
        if charmer is None or not any(charmer is each for each in ctx.targets):
            return R.SKIPPED
        ctx.drop_target(charmer, self.name)
        return R.APPLIED

    @hook("on_forced_save", phase=Phase.EARLY)
    def cant_harm_the_charmer_with_an_ability(self, ctx: ForcedSaveContext) -> R:
        """Its "damaging abilities", for one that is no spell: takes the charmer
        out of a saving throw that deals damage."""
        charmer = self.caster
        if (
            charmer is None
            or not ctx.damaging
            or not any(charmer is each for each in ctx.targets)
        ):
            return R.SKIPPED
        ctx.drop_target(charmer, self.name)
        return R.APPLIED
