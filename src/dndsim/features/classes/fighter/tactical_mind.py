"""Tactical Mind (XPHB 91)."""

from dndsim.features.base import Feature
from dndsim.features.classes.fighter.second_wind import SecondWind
from dndsim.hooks.contexts import CheckResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase

__all__ = ["TacticalMind"]


class TacticalMind(Feature):
    """A use of Second Wind for 1d10 on a failed ability check, kept if the
    check still fails."""

    __slots__ = ()

    ID = "fighter.tactical_mind"
    CLASS = "Fighter"
    LEVEL = 2
    SOURCE_REF = (
        "XPHB 91",
        "You have a mind for tactics on and off the battlefield. When you fail an "
        "ability check, you can expend a use of your Second Wind to push yourself "
        "toward success. Rather than regaining Hit Points, you roll 1d10 and add the "
        "number rolled to the ability check, potentially turning it into a success. "
        "If the check still fails, this use of Second Wind isn't expended.",
    )
    EXPECTATION = "An ability check: nobody makes one in a trial"

    # PHASE: it is spent on a failure, which a bonus given for free may yet undo.
    # After a reroll of the d20, which leaves nothing to add a die for if it
    # succeeds.
    @hook("on_check_resolved", phase=Phase.LATE, order=1, gate=ID)
    def push(self, ctx: CheckResolvedContext) -> R:
        """Adds the die, unless the failure was declared, which none undoes."""
        resources = self.creature.resources
        if not ctx.failed or ctx.forced_failure:
            return R.SKIPPED
        if not resources.can_spend(SecondWind.ID):
            return R.SKIPPED
        ctx.roll.add(dice="1d10")
        if ctx.succeeded:
            resources.spend(SecondWind.ID)
        return R.APPLIED
