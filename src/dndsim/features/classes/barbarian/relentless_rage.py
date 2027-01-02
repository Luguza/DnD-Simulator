"""Relentless Rage (XPHB 53)."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.hooks.contexts import Against, ReducedToZeroContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, RecoveryTrigger

__all__ = ["RelentlessRage"]

_RESTS: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, ALL),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)
_UNLIMITED: Final = 10**6


class RelentlessRage(Feature):
    """A Constitution save against dropping to 0 hit points in a Rage. Its uses
    are a pool only so that they are counted, and forgotten with a rest."""

    __slots__ = ()

    ID = "barbarian.relentless_rage"
    CLASS = "Barbarian"
    LEVEL = 11
    SOURCE_REF = (
        "XPHB 53",
        "Your Rage can keep you fighting despite grievous wounds. If you drop to 0 "
        "Hit Points while your Rage is active and don't die outright, you can make a "
        "DC 10 Constitution saving throw. If you succeed, your Hit Points instead "
        "change to a number equal to twice your Barbarian level. Each time you use "
        "this feature after the first, the DC increases by 5. When you finish a "
        "Short or Long Rest, the DC resets to 10.",
    )
    # No profile: no key is a drop to 0 hit points.
    EXPECTATION = "A drop to 0 hit points: nobody falls in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        spec = ResourceSpec(self.ID, "Relentless Rage", _UNLIMITED, _RESTS)
        owner.resources.add(spec)

    @hook("on_reduced_to_zero")
    def endure(self, ctx: ReducedToZeroContext) -> R:
        """Rolls the save, unless the damage kills outright or something else
        has kept the owner up."""
        me, pool = self.creature, self.creature.resources[self.ID]
        if active_rage(me) is None or ctx.prevented or ctx.overflow >= me.max_hp:
            return R.SKIPPED
        dc = 10 + 5 * (pool.maximum - pool.current)
        me.resources.spend(self.ID)
        against = Against(self.ID)
        if ctx.roll_save(me, Ability.CONSTITUTION, dc=dc, by=None, against=against):
            ctx.prevent(self.ID, hit_points=2 * me.level)
        return R.APPLIED
