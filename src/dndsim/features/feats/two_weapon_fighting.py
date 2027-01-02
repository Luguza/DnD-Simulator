"""Two-Weapon Fighting, a Fighting Style feat (XPHB 210)."""

from dndsim.features.base import Feature
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook

__all__ = ["TwoWeaponFighting"]


class TwoWeaponFighting(Feature):
    """The ability modifier in the damage of the Light property's extra
    attack."""

    __slots__ = ()

    ID = "feat.two_weapon_fighting"
    SOURCE_REF = (
        "XPHB 210, 213",
        "When you make an extra attack as a result of using a weapon that has the "
        "Light property, you can add your ability modifier to the damage of that "
        "attack if you aren't already adding it to the damage. Light: That extra "
        "attack must be made with a different Light weapon, and you don't add your "
        "ability modifier to the extra attack's damage unless that modifier is "
        "negative.",
    )
    # No profile: it is a rider on the one extra attack, not on each hit.
    EXPECTATION = "The extra attack takes a second weapon: a trial's owner has one"

    @hook("on_damage_roll")
    def off_hand(self, ctx: DamageRollContext) -> R:
        """Puts the modifier in the weapon's part, unless something is there: a
        negative one is, and so is one another feature added."""
        part = ctx.damage.weapon
        modifier = self.creature.modifier(ctx.attack.ability)
        if not ctx.attack.light or part is None or part.flat or modifier <= 0:
            return R.SKIPPED
        ctx.damage.replace(part, dice=part.dice, flat=modifier)
        return R.APPLIED
