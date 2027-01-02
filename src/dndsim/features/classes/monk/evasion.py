"""Evasion, the Monk's (XPHB 103)."""

from dndsim.features.base import Feature
from dndsim.hooks.contexts import SaveResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["Evasion"]


class Evasion(Feature):
    """A Dexterity save for half damage leaves none on a success, and half on a
    failure."""

    __slots__ = ()

    ID = "monk.evasion"
    CLASS = "Monk"
    LEVEL = 7
    SOURCE_REF = (
        "XPHB 103",
        "When you're subjected to an effect that allows you to make a Dexterity saving "
        "throw to take only half damage, you instead take no damage if you succeed on "
        "the saving throw and only half damage if you fail. You don't benefit from "
        "this feature if you have the Incapacitated condition.",
    )
    # No profile: `damage_taken` is a hit's, and no key is the damage of a save.
    EXPECTATION = "A Dexterity save for half damage: nobody forces one in a trial"

    @hook("on_save_resolved")
    def evade(self, ctx: SaveResolvedContext) -> R:
        """Lowers both shares, unless the owner is Incapacitated."""
        if ctx.ability is not Ability.DEXTERITY or not ctx.halves_damage:
            return R.SKIPPED
        if self.creature.incapacitated:
            return R.SKIPPED
        ctx.take_none_on_success(self.ID)
        ctx.take_half_on_failure(self.ID)
        return R.APPLIED
