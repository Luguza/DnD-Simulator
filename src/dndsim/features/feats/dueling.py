"""Dueling, a Fighting Style feat (XPHB 209)."""

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Dueling"]


class Dueling(Feature):
    """+2 to the damage of a Melee weapon held in one hand and alone; a Shield
    is no weapon."""

    __slots__ = ()

    ID = "feat.dueling"
    SOURCE_REF = (
        "XPHB 209",
        "When you're holding a Melee weapon in one hand and no other weapons, you "
        "gain a +2 bonus to damage rolls with that weapon.",
    )
    # With that weapon alone, which no key says.
    BUFF_PROFILE = Perturbation(damage_per_hit=2)
    EXPECTATION = {
        "dealt": lambda at: 2 * (21 - at.target_ac + at.strength + at.proficiency) / 20
    }

    @hook("on_damage_roll")
    def duel(self, ctx: DamageRollContext) -> R:
        """Adds the bonus."""
        weapon = ctx.weapon
        if weapon is None or weapon.ranged or weapon.two_handed:
            return R.SKIPPED
        if self.creature.held != (weapon,):
            return R.SKIPPED
        ctx.damage.add(flat=2)
        return R.APPLIED
