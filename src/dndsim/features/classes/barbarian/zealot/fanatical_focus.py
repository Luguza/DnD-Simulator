"""Fanatical Focus (XPHB 57)."""

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.hooks.contexts import SaveResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase

__all__ = ["FanaticalFocus"]


class FanaticalFocus(Feature):
    """Rerolls a failed saving throw, once in each Rage."""

    __slots__ = ("used_in",)

    ID = "barbarian.zealot.fanatical_focus"
    CLASS = "Barbarian"
    SUBCLASS = "Zealot"
    LEVEL = 6
    SOURCE_REF = (
        "XPHB 57, 51",
        "Once per active Rage, if you fail a saving throw, you can reroll it with a "
        "bonus equal to your Rage Damage bonus, and you must use the new roll. Rage "
        "Damage. When you make an attack using Strength—with either a weapon or an "
        "Unarmed Strike—and deal damage to the target, you gain a bonus to the "
        "damage that increases as you gain levels as a Barbarian, as shown in the "
        "Rage Damage column of the Barbarian Features table.",
    )
    # No profile: `target_save` is added to every save, and this is one a Rage.
    EXPECTATION = "The owner's saving throws: nobody forces one in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.used_in: Raging | None = None

    # PHASE: it is spent on a failure, which a bonus given for free may yet undo.
    @hook("on_save_resolved", phase=Phase.LATE, gate=ID)
    def reroll(self, ctx: SaveResolvedContext) -> R:
        """Rerolls, unless the failure was declared, which no roll changes."""
        rage = active_rage(self.creature)
        if rage is None or rage is self.used_in:
            return R.SKIPPED
        if not ctx.failed or ctx.forced_failure:
            return R.SKIPPED
        self.used_in = rage
        ctx.roll.reroll()
        ctx.roll.add(flat=rage.bonus)
        return R.APPLIED
