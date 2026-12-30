"""Great Weapon Fighting, a Fighting Style feat (XPHB 209)."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import WeaponProperty

__all__ = ["GreatWeaponFighting"]


class GreatWeaponFighting(Feature):
    """Every damage die of an attack with a Melee weapon held in two hands,
    whoever added it, counts as 3 at least."""

    __slots__ = ()

    ID = "feat.great_weapon_fighting"
    SOURCE_REF = (
        "XPHB 209",
        "When you roll damage for an attack you make with a Melee weapon that you "
        "are holding with two hands, you can treat any 1 or 2 on a damage die as a "
        "3. The weapon must have the Two-Handed or Versatile property to gain this "
        "benefit.",
    )
    # No profile: no key changes how a die already there is read.
    EXPECTATION = {
        # A 1 gains 2 and a 2 gains 1: half a point for each d6 of the trial's
        # greatsword, two on a hit and two more on a Critical Hit.
        "dealt": lambda at: 2 * (2 + 1) / 6 * (_hit(at) + 1 / 20),
    }

    @hook("on_damage_roll")
    def steady(self, ctx: DamageRollContext) -> R:
        """Raises the low dice."""
        weapon = ctx.weapon
        if weapon is None or weapon.ranged or not weapon.two_handed:
            return R.SKIPPED
        if not (
            weapon.has(WeaponProperty.TWO_HANDED)
            or weapon.has(WeaponProperty.VERSATILE)
        ):
            return R.SKIPPED
        ctx.damage.floor_dice(3)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
