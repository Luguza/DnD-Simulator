"""The state Rage puts a Barbarian in, while it lasts (XPHB 51)."""

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.hooks import contexts as c
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, DamageType

__all__ = ["Raging"]


class Raging(Effect):
    """Rage's benefits, `bonus` its Rage Damage, until the end of `creature`'s
    next turn. An attack roll or a forced save extends it; Incapacitated ends
    it. `strength` is whether the attack under way uses Strength."""

    __slots__ = ("bonus", "creature", "strength")
    ID = "barbarian.raging"

    def __init__(self, creature: Creature, bonus: int) -> None:
        lasts = Duration.until_end_of_next_turn_of(creature.initiative)
        super().__init__(creature, duration=lasts)
        self.creature = creature
        self.bonus = bonus
        self.strength = False

    @hook("on_incoming_damage")
    def resist(self, ctx: c.IncomingDamageContext) -> R:
        ctx.add_resistance(DamageType.BLUDGEONING)
        ctx.add_resistance(DamageType.PIERCING)
        ctx.add_resistance(DamageType.SLASHING)
        return R.APPLIED

    @hook("on_declare_attack")
    def attack_roll(self, ctx: c.AttackDeclaredContext) -> R:
        # Trap: on_hit cannot ask the attack's ability, so it is kept here.
        self.strength = ctx.ability is Ability.STRENGTH
        self.refresh()
        return R.APPLIED

    @hook("on_hit")
    def rage_damage(self, ctx: c.HitContext) -> R:
        if not self.strength:
            return R.SKIPPED
        ctx.damage.add(flat=self.bonus)
        return R.APPLIED

    @hook("on_forced_save")
    def forced_save(self, ctx: c.ForcedSaveContext) -> R:
        self.refresh()
        return R.APPLIED

    @hook("on_ability_check")
    def check(self, ctx: c.AbilityCheckContext) -> R:
        if ctx.ability is not Ability.STRENGTH:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_saving_throw")
    def save(self, ctx: c.SavingThrowContext) -> R:
        if ctx.ability is not Ability.STRENGTH:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_condition_gained")
    def incapacitated(self, ctx: c.ConditionContext) -> R:
        if not self.creature.incapacitated:
            return R.SKIPPED
        self.creature.effects.remove(self)
        return R.APPLIED
