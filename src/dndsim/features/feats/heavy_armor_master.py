"""Heavy Armor Master, a General feat (XPHB 204)."""

from typing import ClassVar, Final

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount, IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["HeavyArmorMaster"]

_TYPES: Final = frozenset(
    {DamageType.BLUDGEONING, DamageType.PIERCING, DamageType.SLASHING}
)


class HeavyArmorMaster(Feature):
    """The Proficiency Bonus off each hit's Bludgeoning, Piercing and Slashing
    damage, in Heavy armor."""

    __slots__ = ()

    ID = "feat.heavy_armor_master"
    SOURCE_REF = (
        "XPHB 204",
        "Damage Reduction. When you're hit by an attack while you're wearing Heavy "
        "armor, any Bludgeoning, Piercing, and Slashing damage dealt to you by that "
        "attack is reduced by an amount equal to your Proficiency Bonus.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "Heavy armor is read off the armour's shape, which natural armour shares, so a "
        "creature in natural armour has the benefit too",
    )
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Reduced(
            Amount(flat=f.creature.proficiency_bonus), _TYPES
        ),
    )
    EXPECTATION = {
        # Off one attack a round, the Slashing one, whose 2d6 + 3 is never less.
        "taken": lambda at: -(21 - at.own_ac + at.foe_to_hit) / 20 * at.proficiency,
    }

    @hook("on_incoming_damage")
    def reduce(self, ctx: IncomingDamageContext) -> R:
        """Reduces it, once for all three types."""
        me = self.creature
        # Heavy armour is the shape with no ability added (`Armour.heavy()`).
        if not ctx.is_hit or me.armour.abilities or _TYPES.isdisjoint(ctx.amounts):
            return R.SKIPPED
        ctx.reduce(flat=me.proficiency_bonus, types=_TYPES)
        return R.APPLIED
