"""Feral Instinct (XPHB 53)."""

from dndsim.features.base import Feature
from dndsim.hooks.contexts import InitiativeContext
from dndsim.hooks.decorator import R, hook

__all__ = ["FeralInstinct"]


class FeralInstinct(Feature):
    """Advantage on Initiative."""

    __slots__ = ()

    ID = "barbarian.feral_instinct"
    CLASS = "Barbarian"
    LEVEL = 7
    SOURCE_REF = (
        "XPHB 53",
        "Your instincts are so honed that you have Advantage on Initiative rolls.",
    )
    EXPECTATION = "Initiative: the order of a trial is fixed"

    @hook("on_initiative_roll")
    def instinct(self, ctx: InitiativeContext) -> R:
        """Grants it."""
        ctx.grant_advantage(self.ID)
        return R.APPLIED
