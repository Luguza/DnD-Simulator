"""Fey Ancestry (XPHB 189)."""

from dndsim.features.base import Feature
from dndsim.hooks.contexts import SavingThrowContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition

__all__ = ["FeyAncestry"]


class FeyAncestry(Feature):
    """Advantage on saves against Charmed."""

    __slots__ = ()

    ID = "species.elf.fey_ancestry"
    SOURCE_REF = (
        "XPHB 189",
        "You have Advantage on saving throws you make to avoid or end the Charmed "
        "condition.",
    )
    # No profile: `target_save` is added to every save, and is no Advantage.
    EXPECTATION = "A save against Charmed: nobody forces one in a trial"

    @hook("on_saving_throw")
    def resist(self, ctx: SavingThrowContext) -> R:
        """Grants it."""
        if Condition.CHARMED not in ctx.against.conditions:
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED
