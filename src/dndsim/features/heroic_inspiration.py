"""Heroic Inspiration (XPHB 368): what a player character's feature gives."""

from collections.abc import Callable
from typing import ClassVar

from dndsim.creatures.effects import Effect, Stacking
from dndsim.hooks.contexts import (
    AttackRollContext,
    CheckResolvedContext,
    Combatant,
    DamageRolledContext,
    DamageThrow,
    SaveResolvedContext,
    SpellDamageRolledContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.constants import NATURAL_ONE, NATURAL_TWENTY

__all__ = ["HeroicInspiration"]


class HeroicInspiration(Effect):
    """One die its owner may roll again, which ends it. A second is lost.

    Each kind of roll has a gate of its own, and a feature that gives this
    `provides()` them all. An attack, a saving throw or a check is rolled again
    when it fails, an Initiative d20 or a damage die when it is below its average,
    and of several damage dice the one with the most to gain."""

    __slots__ = ()

    ID = "heroic_inspiration"
    STACKING = Stacking.REJECT
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 368",
        "If you (a player character) have Heroic Inspiration, you can expend it to "
        "reroll any die immediately after rolling it, and you must use the new roll. "
        "If you gain Heroic Inspiration but already have it, it's lost unless you "
        "give it to a player character who lacks it.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_healing_rolled: a healing die once it is thrown (ANY-DIE)",
        "on_die_rolled: a die added to a D20 Test, for Temporary Hit Points, for a "
        "reduction, or for damage that is no attack's hit and no spell's (ANY-DIE)",
        "Combatant: whether another is a player character, and has it: one gained "
        "beside the first is lost, and never given (PLAYER)",
    )

    def __init__(self, owner: Combatant) -> None:
        super().__init__(owner, charges=1)

    @classmethod
    def gates(cls) -> frozenset[str]:
        """The APL action ids that say what to expend it on."""
        return frozenset(each.gate for each in cls.HANDLERS if each.gate is not None)

    # PHASE: it is spent on a miss, which a bonus given for free may yet undo.
    @hook("on_attack_rolled", phase=Phase.LATE, gate="heroic_inspiration.attack")
    def attack(self, ctx: AttackRollContext) -> R:
        """Rerolls a miss, against the Armor Class before any die it adds."""
        natural, total = ctx.roll.natural, ctx.roll.total
        ac = ctx.defender.armour_class + ctx.attack.ac_bonus.flat_total
        hits = natural == NATURAL_TWENTY or (natural != NATURAL_ONE and total >= ac)
        return self._expend(ctx.roll.reroll, when=not hits)

    # PHASE: it is spent on a failure, which a bonus given for free may yet undo.
    @hook("on_save_resolved", phase=Phase.LATE, gate="heroic_inspiration.save")
    def save(self, ctx: SaveResolvedContext) -> R:
        """Rerolls, unless the failure was declared, which no roll changes."""
        fails = ctx.failed and not ctx.forced_failure
        return self._expend(ctx.roll.reroll, when=fails)

    # PHASE: as for a saving throw.
    @hook("on_check_resolved", phase=Phase.LATE, gate="heroic_inspiration.check")
    def check(self, ctx: CheckResolvedContext) -> R:
        """The same."""
        fails = ctx.failed and not ctx.forced_failure
        return self._expend(ctx.roll.reroll, when=fails)

    # PHASE: as for a saving throw.
    @hook("on_check_resolved", phase=Phase.LATE, gate="heroic_inspiration.initiative")
    def initiative(self, ctx: CheckResolvedContext) -> R:
        """Rerolls an Initiative d20, which has no DC to fail."""
        rolled = ctx.dc is None and ctx.skill is None
        return self._expend(ctx.roll.reroll, when=rolled and ctx.roll.natural <= 10)

    # After what rerolls a damage die for nothing.
    @hook("on_damage_rolled", order=2, gate="heroic_inspiration.damage")
    def damage(self, ctx: DamageRolledContext) -> R:
        """Rerolls a die of an attack's damage."""
        return self._reroll_damage(ctx.thrown)

    @hook("on_spell_damage_rolled", order=2, gate="heroic_inspiration.damage")
    def spell_damage(self, ctx: SpellDamageRolledContext) -> R:
        """Rerolls a die of a spell's damage."""
        return self._reroll_damage(ctx.thrown)

    def _reroll_damage(self, thrown: DamageThrow) -> R:
        # An average die is (sides + 1) / 2.
        low = [die for die in thrown.dice if 2 * die.face < die.sides + 1]
        low.sort(key=lambda die: 2 * die.face - die.sides)
        return self._expend(lambda: thrown.reroll(low[0]), when=bool(low))

    def _expend(self, reroll: Callable[[], int], *, when: bool) -> R:
        if not when:
            return R.SKIPPED
        self.consume()
        reroll()
        return R.APPLIED
