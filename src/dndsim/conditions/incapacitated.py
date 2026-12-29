"""Incapacitated (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from typing import ClassVar

from dndsim.conditions.base import Condition
from dndsim.hooks.contexts import InitiativeContext, SaveResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules import enums

__all__ = ["Helpless", "Incapacitated"]


class Incapacitated(Condition):
    """Unable to act, and surprised when it rolls Initiative."""

    __slots__ = ()

    CONDITION = enums.Condition.INCAPACITATED
    INCAPACITATES = True
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nothing concentrates on anything yet, so there is nothing to break: "
        '"Your Concentration is broken." '
        "(ROADMAP.md § The W0 debt register #46)",
    )

    @hook("on_initiative_roll")
    def surprised(self, ctx: InitiativeContext) -> R:
        """Imposes "If you're Incapacitated when you roll Initiative, you
        have Disadvantage on the roll"."""
        ctx.impose_disadvantage(self.name)
        return R.APPLIED


class Helpless(Incapacitated):
    """What the Paralyzed, Petrified, Stunned and Unconscious conditions share;
    not itself a condition a creature has."""

    __slots__ = ()

    @hook("on_save_resolved", phase=Phase.EARLY)
    def fail_strength_and_dexterity_saves(self, ctx: SaveResolvedContext) -> R:
        """Imposes "You automatically fail Strength and Dexterity saving
        throws", before anything is spent on a roll that cannot help."""
        if ctx.ability not in (enums.Ability.STRENGTH, enums.Ability.DEXTERITY):
            return R.SKIPPED
        ctx.fail(self.name)
        return R.APPLIED
