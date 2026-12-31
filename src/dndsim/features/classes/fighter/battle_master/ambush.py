"""Ambush, a Battle Master maneuver (XPHB 94)."""

from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
)
from dndsim.hooks.contexts import AbilityCheckContext, InitiativeContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["Ambush"]


class Ambush(Feature):
    """A Superiority Die on a Dexterity (Stealth) check or an Initiative roll."""

    __slots__ = ()

    ID = "maneuver.ambush"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 94, 93",
        "When you make a Dexterity (Stealth) check or an Initiative roll, you can "
        "expend one Superiority Die and add the die to the roll, unless you have the "
        "Incapacitated condition. Combat Superiority. You have four Superiority Dice, "
        "which are d8.",
    )
    # No profile: neither roll is an attack's.
    EXPECTATION = (
        "Initiative and Stealth: the order of a trial is fixed, and nobody hides"
    )

    @hook("on_initiative_roll", gate=ID)
    def initiative(self, ctx: InitiativeContext) -> R:
        """Adds the die to an Initiative roll."""
        return self._add(ctx)

    @hook("on_ability_check", gate=ID)
    def stealth(self, ctx: AbilityCheckContext) -> R:
        """Adds it to a Dexterity (Stealth) check."""
        if ctx.ability is not Ability.DEXTERITY or ctx.skill != "Stealth":
            return R.SKIPPED
        return self._add(ctx)

    def _add(self, ctx: InitiativeContext | AbilityCheckContext) -> R:
        me = self.creature
        if me.incapacitated or not has_die(me):
            return R.SKIPPED
        ctx.bonus.add(dice=spend_die(me))
        return R.APPLIED
