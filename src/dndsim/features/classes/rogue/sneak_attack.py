"""Sneak Attack (XPHB 128). `docs/decisions.md` § w3d."""

from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import Combatant, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition, WeaponProperty

__all__ = ["SneakAttack"]


class SneakAttack(Feature):
    """The Sneak Attack column's dice, once per turn, on a hit with a Finesse
    or Ranged weapon and either Advantage or an ally beside the target."""

    __slots__ = ("dice",)

    ID = "rogue.sneak_attack"
    CLASS = "Rogue"
    SOURCE_REF = (
        "XPHB 128",
        "Once per turn, you can deal an extra 1d6 damage to one creature you hit "
        "with an attack roll if you have Advantage on the roll and the attack "
        "uses a Finesse or a Ranged weapon. The extra damage's type is the same "
        "as the weapon's type. You don't need Advantage on the attack roll if at "
        "least one of your allies is within 5 feet of the target, the ally "
        "doesn't have the Incapacitated condition, and you don't have "
        "Disadvantage on the attack roll.",
    )
    EXPECTATION = {
        # 1d6 for every two levels, rounded up, doubled on a Critical Hit, on
        # the turn's one attack, which an ally beside the foe allows.
        "dealt": lambda at: (
            (3.5 * ((at.level + 1) // 2))
            * (21 - at.target_ac + at.dexterity + at.proficiency + 1)
            / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = self.table_dice("Sneak Attack")

    def _flanked(self, target: Combatant) -> bool:
        """Whether an ally that is not Incapacitated is within 5 feet of
        `target`."""
        return any(
            near.is_ally_of(self.owner)
            and Condition.INCAPACITATED not in near.conditions
            for near in target.within(5)
        )

    @hook("on_hit", once_per=Reset.TURN)
    def sneak_attack(self, ctx: HitContext) -> R:
        """Adds the dice, in the weapon's damage type."""
        weapon = ctx.weapon
        if weapon is None:
            return R.SKIPPED
        if not (weapon.ranged or weapon.has(WeaponProperty.FINESSE)):
            return R.SKIPPED
        attack = ctx.attack
        if not attack.had_advantage and (
            attack.had_disadvantage or not self._flanked(ctx.defender)
        ):
            return R.SKIPPED
        ctx.damage.add(dice=self.dice)
        return R.APPLIED
