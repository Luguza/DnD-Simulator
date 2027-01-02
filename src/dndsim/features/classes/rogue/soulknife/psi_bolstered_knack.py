"""Psi-Bolstered Knack (XPHB 135)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY
from dndsim.hooks.contexts import CheckResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase

__all__ = ["PsiBolsteredKnack"]


class PsiBolsteredKnack(Feature):
    """A Psionic Energy Die on a failed check with a skill the owner is
    proficient in, kept if the check still fails."""

    __slots__ = ("die",)

    ID = "rogue.soulknife.psi_bolstered_knack"
    CLASS = "Rogue"
    SUBCLASS = "Soulknife"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 135",
        "If you fail an ability check using a skill or tool with which you have "
        "proficiency, you can roll one Psionic Energy Die and add the number rolled "
        "to the check, potentially turning failure into success. The die is "
        "expended only if the roll then succeeds.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_check_resolved: the tool a check uses, and the owner's tool "
        "proficiencies: a failed check with a tool gets no die (TOOL)",
    )
    EXPECTATION = "A skill check: nobody makes one in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.die = self.table_dice("Die Size")

    # PHASE: it is spent on a failure, which a bonus given for free may yet undo.
    # After a reroll of the d20, which leaves nothing to add a die for if it
    # succeeds.
    @hook("on_check_resolved", phase=Phase.LATE, order=1, gate=ID)
    def bolster(self, ctx: CheckResolvedContext) -> R:
        """Adds the die, unless none of its faces would make the check succeed."""
        me, roll, dc = self.creature, ctx.roll, ctx.dc
        if dc is None or not ctx.failed or ctx.forced_failure:
            return R.SKIPPED
        if ctx.skill not in me.stats.skills or dc - roll.total > self.die.sides:
            return R.SKIPPED
        if not me.resources.can_spend(ENERGY):
            return R.SKIPPED
        roll.add(dice=self.die)
        if ctx.succeeded:
            me.resources.spend(ENERGY)
        return R.APPLIED
