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


class Raging(Effect):
    """Rage while it is active, each handler one heading of `SOURCE_REF`; it
    ends on its deadline, or as the owner gains a condition that
    Incapacitates it."""

    __slots__ = ("bonus", "creature", "limit")

    ID = "barbarian.raging"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 51",
        "Damage Resistance. You have Resistance to Bludgeoning, Piercing, and "
        "Slashing damage. Rage Damage. When you make an attack using "
        "Strength—with either a weapon or an Unarmed Strike—and deal damage to "
        "the target, you gain a bonus to the damage that increases as you gain "
        "levels as a Barbarian, as shown in the Rage Damage column of the "
        "Barbarian Features table. Strength Advantage. You have Advantage on "
        "Strength checks and Strength saving throws. No Concentration or Spells. "
        "You can't maintain Concentration, and you can't cast spells. Duration. "
        "The Rage lasts until the end of your next turn, and it ends early if you "
        "don Heavy armor or have the Incapacitated condition. If your Rage is still "
        "active on your next turn, you can extend the Rage for another round "
        "by doing one of the following: Make an attack roll against an enemy. "
        "Force an enemy to make a saving throw. Take a Bonus Action to extend "
        "your Rage. Each time the Rage is extended, it lasts until the end of "
        "your next turn. You can maintain a Rage for up to 10 minutes.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "No Concentration or Spells is not enforced: nothing casts yet (debt #46)",
        "donning Heavy armor does not end it: no Command puts armour on",
    )

    def __init__(self, owner: Creature, *, duration: Duration, bonus: int) -> None:
        super().__init__(owner, duration=duration)
        self.creature = owner
        self.bonus = bonus
        self.limit = Duration.minutes(10).resolve(owner.effects.now)

    @classmethod
    def of(cls, creature: Creature) -> "Raging | None":
        """The Rage active on `creature`, or `None`. Each Rage entered is a new
        object, and one extended stays the same."""
        return next((e for e in creature.effects if type(e) is cls), None)

    def refresh(self) -> None:
        """Duration: until the end of the owner's next turn, and never past 10
        minutes from when the Rage began."""
        super().refresh()
        self.expiry = min(self.expiry or self.limit, self.limit, key=lambda e: e.end)

    @hook("on_condition_gained")
    def incapacitated(self, ctx: ConditionContext) -> R:
        """Duration: ends the Rage if the owner is now Incapacitated."""
        if not self.creature.incapacitated:
            return R.SKIPPED
        self.creature.effects.remove(self)
        return R.APPLIED

    @hook("on_declare_attack")
    def extend_on_attack(self, ctx: AttackDeclaredContext) -> R:
        """Duration: an attack roll against an enemy extends it."""
        if not self.creature.is_enemy_of(ctx.defender):
            return R.SKIPPED
        self.refresh()
        return R.APPLIED

    @hook("on_forced_save")
    def extend_on_save(self, ctx: ForcedSaveContext) -> R:
        """Duration: forcing an enemy to make a saving throw extends it."""
        if not any(self.creature.is_enemy_of(target) for target in ctx.targets):
            return R.SKIPPED
        self.refresh()
        return R.APPLIED

    @hook("on_damage_roll")
    def rage_damage(self, ctx: DamageRollContext) -> R:
        """Rage Damage: the bonus, to a Strength attack's damage."""
        if ctx.attack.ability is not Ability.STRENGTH:
            return R.SKIPPED
        ctx.damage.add(flat=self.bonus)
        return R.APPLIED

    @hook("on_incoming_damage")
    def resistance(self, ctx: IncomingDamageContext) -> R:
        """Damage Resistance."""
        ctx.add_resistance(DamageType.BLUDGEONING)
        ctx.add_resistance(DamageType.PIERCING)
        ctx.add_resistance(DamageType.SLASHING)
        return R.APPLIED

    @hook("on_ability_check")
    def strength_checks(self, ctx: AbilityCheckContext) -> R:
        """Strength Advantage, on a check."""
        if ctx.ability is not Ability.STRENGTH:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_saving_throw")
    def strength_saves(self, ctx: SavingThrowContext) -> R:
        """Strength Advantage, on a save."""
        if ctx.ability is not Ability.STRENGTH:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED
