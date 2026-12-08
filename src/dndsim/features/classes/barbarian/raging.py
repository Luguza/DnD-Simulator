"""`Raging`, the state Rage enters (XPHB 51, "While active, your Rage follows
the rules below"). `docs/decisions.md` § w3d."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    AttackDeclaredContext,
    ConditionContext,
    DamageRollContext,
    ForcedSaveContext,
    IncomingDamageContext,
    SavingThrowContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, DamageType

__all__ = ["Raging"]

_STR = Ability.STRENGTH


class Raging(Effect):
    """Rage while it is active; it ends on its deadline, or as the owner gains
    a condition that Incapacitates it."""

    __slots__ = ("bonus", "creature", "strength")

    ID = "barbarian.raging"
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "Concentration and spellcasting are not forbidden: nothing casts "
        "until W5 (ROADMAP.md § The W0 debt register #46)",
        "an attack roll or a forced save against an ally extends it too, as "
        "a handler cannot ask whose side a creature is on (#90)",
    )

    def __init__(self, owner: Creature, *, duration: Duration, bonus: int) -> None:
        super().__init__(owner, duration=duration)
        self.creature = owner
        self.bonus = bonus
        # Trap: what the attack being resolved uses, read from its declaration
        # because the damage roll does not carry it (#89).
        self.strength = False

    def _ended(self) -> bool:
        """Ends the Rage if the owner is Incapacitated, and says whether it has."""
        if not self.creature.incapacitated:
            return False
        self.creature.effects.remove(self)
        return True

    @hook("on_condition_gained")
    def incapacitated(self, ctx: ConditionContext) -> R:
        """ "it ends early if you ... have the Incapacitated condition"."""
        return R.APPLIED if self._ended() else R.SKIPPED

    @hook("on_declare_attack")
    def extend_on_attack(self, ctx: AttackDeclaredContext) -> R:
        """ "Make an attack roll against an enemy" extends the Rage."""
        if self._ended():
            return R.SKIPPED
        self.strength = ctx.ability is _STR
        self.refresh()
        return R.APPLIED

    @hook("on_forced_save")
    def extend_on_save(self, ctx: ForcedSaveContext) -> R:
        """ "Force an enemy to make a saving throw" extends the Rage."""
        if self._ended():
            return R.SKIPPED
        self.refresh()
        return R.APPLIED

    @hook("on_damage_roll")
    def rage_damage(self, ctx: DamageRollContext) -> R:
        """ "When you make an attack using Strength ... you gain a bonus to
        the damage"."""
        if not self.strength or self._ended():
            return R.SKIPPED
        ctx.damage.add(flat=self.bonus)
        return R.APPLIED

    @hook("on_incoming_damage")
    def resistance(self, ctx: IncomingDamageContext) -> R:
        """ "You have Resistance to Bludgeoning, Piercing, and Slashing damage."""
        if self._ended():
            return R.SKIPPED
        ctx.add_resistance(DamageType.BLUDGEONING)
        ctx.add_resistance(DamageType.PIERCING)
        ctx.add_resistance(DamageType.SLASHING)
        return R.APPLIED

    @hook("on_ability_check")
    def strength_checks(self, ctx: AbilityCheckContext) -> R:
        """ "You have Advantage on Strength checks"."""
        if ctx.ability is not _STR or self._ended():
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_saving_throw")
    def strength_saves(self, ctx: SavingThrowContext) -> R:
        """ "... and Strength saving throws."""
        if ctx.ability is not _STR or self._ended():
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED
