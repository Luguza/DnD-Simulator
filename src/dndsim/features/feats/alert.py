"""Alert, an Origin feat (XPHB 200)."""

from typing import ClassVar

from dndsim.features.base import Feature
from dndsim.hooks.contexts import InitiativeContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Alert"]


class Alert(Feature):
    """The Proficiency Bonus on Initiative rolls."""

    __slots__ = ()

    ID = "feat.alert"
    SOURCE_REF = (
        "XPHB 200",
        "Initiative Proficiency. When you roll Initiative, you can add your "
        "Proficiency Bonus to the roll. Initiative Swap. Immediately after you roll "
        "Initiative, you can swap your Initiative with the Initiative of one willing "
        "ally in the same combat. You can't make this swap if you or the ally has the "
        "Incapacitated condition.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_initiative_roll: two creatures trading places in the order once both have "
        "rolled: Initiative Swap (SEAT-SWAP)",
    )
    # No profile: no key is a place in the order.
    EXPECTATION = "Initiative: the order of a trial is fixed"

    @hook("on_initiative_roll")
    def proficiency(self, ctx: InitiativeContext) -> R:
        """Initiative Proficiency."""
        ctx.bonus.add(flat=self.creature.proficiency_bonus)
        return R.APPLIED
