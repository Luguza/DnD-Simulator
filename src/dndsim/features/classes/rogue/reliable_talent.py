"""Reliable Talent (XPHB 130)."""

from typing import ClassVar

from dndsim.features.base import Feature
from dndsim.hooks.contexts import AbilityCheckContext
from dndsim.hooks.decorator import R, hook

__all__ = ["ReliableTalent"]


class ReliableTalent(Feature):
    """No d20 below 10 on a check with a skill the owner is proficient in."""

    __slots__ = ()

    ID = "rogue.reliable_talent"
    CLASS = "Rogue"
    LEVEL = 7
    SOURCE_REF = (
        "XPHB 130",
        "Whenever you make an ability check that uses one of your skill or tool "
        "proficiencies, you can treat a d20 roll of 9 or lower as a 10.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_ability_check: the tool a check uses, and the owner's tool "
        "proficiencies: a check with a tool is not floored (TOOL)",
    )
    EXPECTATION = "A skill check: nobody makes one in a trial"

    @hook("on_ability_check")
    def floor(self, ctx: AbilityCheckContext) -> R:
        """Floors the d20 at 10."""
        if ctx.skill not in self.creature.stats.skills:
            return R.SKIPPED
        ctx.roll.floor(10)
        return R.APPLIED
