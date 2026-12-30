"""Indomitable (XPHB 92)."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import SaveResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["Indomitable"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class Indomitable(Feature):
    """Rerolls a failed saving throw, a Death Saving Throw too, and adds the
    owner's level."""

    __slots__ = ()

    ID = "fighter.indomitable"
    CLASS = "Fighter"
    LEVEL = 9
    SOURCE_REF = (
        "XPHB 92",
        "If you fail a saving throw, you can reroll it with a bonus equal to your "
        "Fighter level. You must use the new roll, and you can't use this feature "
        "again until you finish a Long Rest. You can use this feature twice before a "
        "Long Rest starting at level 13 and three times before a Long Rest starting "
        "at level 17.",
    )
    # No profile: `target_save` is added to every save, and this is one a rest.
    EXPECTATION = "The owner's saving throws: nobody forces one in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        uses = 1 + (owner.level >= 13) + (owner.level >= 17)
        owner.resources.add(ResourceSpec(self.ID, "Indomitable", uses, _RECOVERY))

    # PHASE: it is spent on a failure, which a bonus given for free may yet undo.
    # After a reroll that costs less than a use a Long Rest regains.
    @hook("on_save_resolved", phase=Phase.LATE, order=1, gate=ID)
    def reroll(self, ctx: SaveResolvedContext) -> R:
        """Rerolls, unless the failure was declared, which no roll changes."""
        me = self.creature
        if not ctx.failed or ctx.forced_failure:
            return R.SKIPPED
        if not me.resources.can_spend(self.ID):
            return R.SKIPPED
        me.resources.spend(self.ID)
        ctx.roll.reroll()
        ctx.roll.add(flat=me.level)
        return R.APPLIED
