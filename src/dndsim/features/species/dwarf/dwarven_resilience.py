"""Dwarven Resilience (XPHB 188)."""

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.hooks.contexts import IncomingDamageContext, SavingThrowContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition, DamageType

__all__ = ["DwarvenResilience"]


class DwarvenResilience(Feature):
    """Resistance to Poison damage, and Advantage on saves against Poisoned."""

    __slots__ = ()

    ID = "species.dwarf.dwarven_resilience"
    SOURCE_REF = (
        "XPHB 188",
        "You have Resistance to Poison damage. You also have Advantage on saving "
        "throws you make to avoid or end the Poisoned condition.",
    )
    # No key is Advantage on a saving throw.
    BUFF_PROFILE = Perturbation(damage_taken=Resistance(frozenset({DamageType.POISON})))
    EXPECTATION = {
        # Half of one attack, if it is Poison: of d6s, rounding down keeps off 1/4
        # more. Nobody is poisoned.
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
        """Gives the Resistance."""
        ctx.add_resistance(DamageType.POISON)
        return R.APPLIED

    @hook("on_saving_throw")
    def withstand(self, ctx: SavingThrowContext) -> R:
        """Grants the Advantage."""
        if Condition.POISONED not in ctx.against.conditions:
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED
