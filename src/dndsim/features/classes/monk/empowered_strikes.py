"""Empowered Strikes (XPHB 103)."""

from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import Feature
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["EmpoweredStrikes"]


class EmpoweredStrikes(Feature):
    """Force damage for an Unarmed Strike, when the owner's policy says so."""

    __slots__ = ()

    ID = "monk.empowered_strikes"
    CLASS = "Monk"
    LEVEL = 6
    SOURCE_REF = (
        "XPHB 103",
        "Whenever you deal damage with your Unarmed Strike, it can deal your choice of "
        "Force damage or its normal damage type.",
    )
    # No profile: no key is a damage type.
    EXPECTATION = "Force for Bludgeoning: the foe takes as much of either in a trial"

    @hook("on_damage_roll", gate=ID)
    def empower(self, ctx: DamageRollContext) -> R:
        """Makes the strike deal Force, what has a type of its own excepted."""
        if ctx.weapon != UNARMED_STRIKE:
            return R.SKIPPED
        ctx.damage.retype(DamageType.FORCE)
        return R.APPLIED
