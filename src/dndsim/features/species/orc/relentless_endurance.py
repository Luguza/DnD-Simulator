"""Relentless Endurance (XPHB 195)."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import ReducedToZeroContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["RelentlessEndurance"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class RelentlessEndurance(Feature):
    """1 hit point instead of 0, once a Long Rest."""

    __slots__ = ()

    ID = "species.orc.relentless_endurance"
    SOURCE_REF = (
        "XPHB 195",
        "When you are reduced to 0 Hit Points but not killed outright, you can drop to "
        "1 Hit Point instead. Once you use this trait, you can't do so again until you "
        "finish a Long Rest.",
    )
    # No profile: no key is a drop to 0 hit points.
    EXPECTATION = "A drop to 0 hit points: nobody falls in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        spec = ResourceSpec(self.ID, "Relentless Endurance", 1, _RECOVERY)
        owner.resources.add(spec)

    # After what keeps the owner up for less than the one use.
    @hook("on_reduced_to_zero", order=1, gate=ID)
    def endure(self, ctx: ReducedToZeroContext) -> R:
        """Stays up, unless the damage kills outright or something else has kept the
        owner up."""
        me = self.creature
        if ctx.prevented or ctx.overflow >= me.max_hp:
            return R.SKIPPED
        if not me.resources.can_spend(self.ID):
            return R.SKIPPED
        me.resources.spend(self.ID)
        ctx.prevent(self.ID)
        return R.APPLIED
