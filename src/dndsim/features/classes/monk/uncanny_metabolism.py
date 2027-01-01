"""Uncanny Metabolism (XPHB 102)."""

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.focus import FOCUS
from dndsim.features.params import Param
from dndsim.hooks.contexts import Amount, Heal, InitiativeContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["UncannyMetabolism"]


class UncannyMetabolism(Feature):
    """Every Focus Point back and some hit points, as the owner rolls Initiative."""

    __slots__ = ("dice",)

    ID = "monk.uncanny_metabolism"
    CLASS = "Monk"
    LEVEL = 2
    PARAMS = (
        Param(
            "expended",
            "the fewest expended Focus Points worth the use; 0 for the healing alone",
            default="1",
        ),
    )
    SOURCE_REF = (
        "XPHB 102",
        "When you roll Initiative, you can regain all expended Focus Points. When you "
        "do so, roll your Martial Arts die, and regain a number of Hit Points equal to "
        "your Monk level plus the number rolled. Once you use this feature, you can't "
        "use it again until you finish a Long Rest.",
    )
    # No profile: no key is a point or healing.
    EXPECTATION = "Initiative: the order of a trial is fixed, and nobody rolls it"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = self.table_dice("Martial Arts")
        rest = (Recovery(RecoveryTrigger.LONG_REST, ALL),)
        owner.resources.add(ResourceSpec(self.ID, "Uncanny Metabolism", 1, rest))

    @hook("on_initiative_roll", gate=ID)
    def metabolise(self, ctx: InitiativeContext) -> R:
        """Restores the points and heals, if there is anything to regain."""
        me = self.creature
        pool = me.resources[FOCUS]
        expended = pool.maximum - pool.current
        if expended < ctx.choices["expended"] or not me.resources.can_spend(self.ID):
            return R.SKIPPED
        if not expended and me.hp >= me.max_hp:
            return R.SKIPPED
        me.resources.spend(self.ID)
        me.resources.restore(FOCUS, ALL)
        ctx.follow_up(Heal(me, Amount(self.dice, me.level), me))
        return R.APPLIED
