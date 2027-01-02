"""Danger Sense (XPHB 52)."""

from dndsim.features.base import Feature
from dndsim.hooks.contexts import SavingThrowContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["DangerSense"]


class DangerSense(Feature):
    """Advantage on Dexterity saving throws."""

    __slots__ = ()

    ID = "barbarian.danger_sense"
    CLASS = "Barbarian"
    LEVEL = 2
    SOURCE_REF = (
        "XPHB 52",
        "You gain an uncanny sense of when things aren't as they should be, giving "
        "you an edge when you dodge perils. You have Advantage on Dexterity saving "
        "throws unless you have the Incapacitated condition.",
    )
    # No profile: `target_save` is added to every save, and is no Advantage.
    EXPECTATION = "A Dexterity save of the owner's: nobody forces one in a trial"

    @hook("on_saving_throw")
    def sense(self, ctx: SavingThrowContext) -> R:
        """Grants it, unless the owner is Incapacitated."""
        if ctx.ability is not Ability.DEXTERITY or self.creature.incapacitated:
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED
