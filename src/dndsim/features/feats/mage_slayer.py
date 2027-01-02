"""Mage Slayer, a General feat (XPHB 205)."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import (
    Combatant,
    ConcentrationCheckContext,
    CreatureTestContext,
    IncomingDamageContext,
    SaveResolvedContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import Ability, RecoveryTrigger

__all__ = ["MageSlayer"]

_MENTAL: Final = frozenset({Ability.INTELLIGENCE, Ability.WISDOM, Ability.CHARISMA})
_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, ALL),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class MageSlayer(Feature):
    """Disadvantage on the Concentration save the owner's damage calls for, and one
    failed mental save a rest turned into a success. The Builder applies the
    Ability Score Increase.

    `damaged` are the creatures the last damage to each of which was the owner's."""

    __slots__ = ("damaged",)

    ID = "feat.mage_slayer"
    SOURCE_REF = (
        "XPHB 205",
        "Ability Score Increase. Increase your Strength or Dexterity score by 1, to a "
        "maximum of 20. Concentration Breaker. When you damage a creature that is "
        "Concentrating, it has Disadvantage on the saving throw it makes to maintain "
        "Concentration. Guarded Mind. If you fail an Intelligence, a Wisdom, or a "
        "Charisma saving throw, you can cause yourself to succeed instead. Once you "
        "use this benefit, you can't use it again until you finish a Short or Long "
        "Rest.",
    )
    # No profile: no key is a Concentration save, and `target_save` is added to
    # every save, where this is one a rest.
    EXPECTATION = (
        "Saving throws: nobody concentrates in a trial, or forces one on the owner"
    )

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.damaged: set[Combatant] = set()
        owner.resources.add(ResourceSpec(self.ID, "Guarded Mind", 1, _RECOVERY))

    @hook("on_observed_damage")
    def damage(self, ctx: IncomingDamageContext) -> R:
        """Notes whose damage the creature's next Concentration save is for."""
        foe, mine = ctx.defender, ctx.attacker is self.owner
        if mine is (foe in self.damaged):
            return R.SKIPPED
        if mine:
            self.damaged.add(foe)
        else:
            self.damaged.remove(foe)
        return R.APPLIED

    @hook("on_observed_test")
    def concentration_breaker(self, ctx: CreatureTestContext) -> R:
        """Concentration Breaker."""
        if not isinstance(ctx, ConcentrationCheckContext):
            return R.SKIPPED
        if ctx.creature not in self.damaged:
            return R.SKIPPED
        self.damaged.remove(ctx.creature)
        ctx.impose_disadvantage(self.ID)
        return R.APPLIED

    # PHASE: it is spent on a failure, which a bonus given for free may yet undo.
    # After a reroll, which may do as much and costs less.
    @hook("on_save_resolved", phase=Phase.LATE, order=2, gate=ID)
    def guarded_mind(self, ctx: SaveResolvedContext) -> R:
        """Guarded Mind."""
        resources = self.creature.resources
        if not ctx.failed or ctx.ability not in _MENTAL:
            return R.SKIPPED
        if not resources.can_spend(self.ID):
            return R.SKIPPED
        resources.spend(self.ID)
        ctx.succeed(self.ID)
        return R.APPLIED
