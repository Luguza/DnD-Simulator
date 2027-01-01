"""Celestial Resistance (XPHB 186)."""

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.hooks.contexts import IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["CelestialResistance"]


class CelestialResistance(Feature):
    """Resistance to Necrotic and Radiant damage."""

    __slots__ = ()

    ID = "species.aasimar.celestial_resistance"
    SOURCE_REF = (
        "XPHB 186",
        "You have Resistance to Necrotic damage and Radiant damage.",
    )
    BUFF_PROFILE = Perturbation(
        damage_taken=Resistance(frozenset({DamageType.NECROTIC, DamageType.RADIANT}))
    )
    EXPECTATION = {
        # Half of one attack, if it is of either type: of d6s, rounding down keeps off
        # 1/4 more.
        "taken": lambda at: (
            -(
                (21 - at.own_ac + at.foe_to_hit)
                / 20
                * ((3.5 * at.foe_dice + at.foe_flat) / 2 + 1 / 4)
                + 3.5 * at.foe_dice / 2 / 20
            )
        ),
    }

    @hook("on_incoming_damage")
    def resist(self, ctx: IncomingDamageContext) -> R:
        """Gives both."""
        ctx.add_resistance(DamageType.NECROTIC)
        ctx.add_resistance(DamageType.RADIANT)
        return R.APPLIED
