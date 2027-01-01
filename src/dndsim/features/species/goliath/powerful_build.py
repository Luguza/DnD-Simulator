"""Powerful Build (XPHB 192)."""

from typing import ClassVar

from dndsim.features.base import Feature
from dndsim.hooks.contexts import AbilityCheckContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition

__all__ = ["PowerfulBuild"]


class PowerfulBuild(Feature):
    """Advantage on the check that escapes a grapple."""

    __slots__ = ()

    ID = "species.goliath.powerful_build"
    SOURCE_REF = (
        "XPHB 192",
        "You have Advantage on any ability check you make to end the Grappled "
        "condition. You also count as one size larger when determining your carrying "
        "capacity.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nothing has a weight, so nobody has a carrying capacity: counting as one size "
        "larger for it (WEIGHT)",
    )
    # No profile: no key is an ability check.
    EXPECTATION = "Checks against a grapple: nobody is Grappled in a trial"

    @hook("on_ability_check")
    def escape(self, ctx: AbilityCheckContext) -> R:
        """Gives the Advantage."""
        if Condition.GRAPPLED not in ctx.against.conditions:
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED
