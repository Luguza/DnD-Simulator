"""Thrown Weapon Fighting, a Fighting Style feat (XPHB 210)."""

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import WeaponProperty

__all__ = ["ThrownWeaponFighting"]


class ThrownWeaponFighting(Feature):
    """+2 to the damage of a weapon thrown, and not of the same one swung."""

    __slots__ = ()

    ID = "feat.thrown_weapon_fighting"
    SOURCE_REF = (
        "XPHB 210",
        "When you hit with a ranged attack roll using a weapon that has the Thrown "
        "property, you gain a +2 bonus to the damage roll.",
    )
    # On a throw alone, which no key says.
    BUFF_PROFILE = Perturbation(damage_per_hit=2)
    EXPECTATION = {
        # One throw a round.
        "dealt": lambda at: 2 * (21 - at.target_ac + at.strength + at.proficiency) / 20
    }

    @hook("on_damage_roll")
    def throw(self, ctx: DamageRollContext) -> R:
        """Adds the bonus."""
        weapon = ctx.weapon
        if weapon is None or not weapon.has(WeaponProperty.THROWN):
            return R.SKIPPED
        if not ctx.attack.ranged:
            return R.SKIPPED
        ctx.damage.add(flat=2)
        return R.APPLIED
