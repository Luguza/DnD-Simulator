"""Sneak Attack (XPHB 128). `docs/decisions.md` § w3d."""

from typing import ClassVar

from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import AttackRollContext, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import WeaponProperty

__all__ = ["SneakAttack"]


class SneakAttack(Feature):
    """The Sneak Attack column's dice, once per turn, on a hit with Advantage
    and a Finesse or Ranged weapon."""

    __slots__ = ("advantage", "dice")

    ID = "rogue.sneak_attack"
    CLASS = "Rogue"
    SOURCE_REF = (
        "XPHB 128",
        "Once per turn, you can deal an extra 1d6 damage to one creature you hit "
        "with an attack roll if you have Advantage on the roll and the attack "
        "uses a Finesse or a Ranged weapon. The extra damage's type is the same "
        "as the weapon's type.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "an ally within 5 feet of the target never stands in for Advantage, as "
        "a handler cannot ask who stands near a creature (ROADMAP.md § The W0 "
        "debt register #90)",
    )

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = self.table_dice("Sneak Attack")
        # Trap: read from the roll because the hit does not carry it (#89).
        self.advantage = False

    @hook("on_attack_rolled")
    def note_advantage(self, ctx: AttackRollContext) -> R:
        """Remembers whether the roll had Advantage; changes nothing."""
        self.advantage = ctx.had_advantage
        return R.SKIPPED

    @hook("on_hit", once_per=Reset.TURN)
    def sneak_attack(self, ctx: HitContext) -> R:
        """Adds the dice, in the weapon's damage type."""
        weapon = ctx.weapon
        if not self.advantage or weapon is None:
            return R.SKIPPED
        if not (weapon.ranged or weapon.has(WeaponProperty.FINESSE)):
            return R.SKIPPED
        ctx.damage.add(dice=self.dice, damage_type=weapon.damage_type)
        return R.APPLIED
