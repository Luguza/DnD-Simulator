"""Sneak Attack (XPHB 129)."""

from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.params import FeatureParams, Scaling
from dndsim.hooks.contexts import AttackRollContext, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import WeaponProperty

__all__ = ["SNEAK_ATTACK", "SneakAttack"]

SNEAK_ATTACK = Scaling("Rogue", "Sneak Attack")


class SneakAttack(Feature):
    """`dice` more damage, once per turn, on a hit with Advantage and a Finesse
    or Ranged weapon. `advantage` is whether the roll under way had it."""

    __slots__ = ("advantage", "dice")
    ID = "rogue.sneak_attack"
    source_ref = (
        "XPHB 129",
        "Once per turn, you can deal an extra 1d6 damage to one creature you "
        "hit with an attack roll if you have Advantage on the roll and the "
        "attack uses a Finesse or a Ranged weapon. The extra damage's type is "
        "the same as the weapon's type. [...] The extra damage increases as "
        "you gain Rogue levels, as shown in the Sneak Attack column of the "
        "Rogue Features table.",
    )
    NEEDS_HOOK = (
        "no handler can ask who stands within 5 feet of the target (ROADMAP.md "
        "§ The W0 debt register #89): \"You don't need Advantage on the attack "
        "roll if at least one of your allies is within 5 feet of the target, "
        "the ally doesn't have the Incapacitated condition, and you don't have "
        'Disadvantage on the attack roll."',
    )

    def __init__(self, owner: Creature, params: FeatureParams) -> None:
        super().__init__(owner, params)
        self.dice = params.dice(SNEAK_ATTACK)
        self.advantage = False

    @hook("on_attack_rolled")
    def rolled(self, ctx: AttackRollContext) -> R:
        # Trap: on_hit cannot ask the roll's Advantage, so it is kept here.
        self.advantage = ctx.had_advantage
        return R.SKIPPED

    @hook("on_hit", once_per=Reset.TURN)
    def sneak(self, ctx: HitContext) -> R:
        weapon = ctx.weapon
        if not self.advantage or weapon is None:
            return R.SKIPPED
        if not (weapon.ranged or weapon.has(WeaponProperty.FINESSE)):
            return R.SKIPPED
        ctx.damage.add(dice=self.dice, damage_type=weapon.damage_type)
        return R.APPLIED
