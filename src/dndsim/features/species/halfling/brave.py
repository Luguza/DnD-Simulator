"""Brave (XPHB 193)."""

from dndsim.features.base import Feature
from dndsim.hooks.contexts import SavingThrowContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition

__all__ = ["Brave"]


class Brave(Feature):
    """Advantage on a saving throw against being Frightened."""

    __slots__ = ()

    ID = "species.halfling.brave"
    SOURCE_REF = (
        "XPHB 193",
        "You have Advantage on saving throws you make to avoid or end the Frightened "
        "condition.",
    )
    # No profile: `target_save` is added to every save.
    EXPECTATION = "The owner's saving throws: nobody forces one in a trial"

    @hook("on_saving_throw")
    def steel(self, ctx: SavingThrowContext) -> R:
        """Gives the Advantage."""
        if Condition.FRIGHTENED not in ctx.against.conditions:
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED
