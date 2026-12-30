"""Battering Roots (XPHB 56)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import Weapon as HeldWeapon
from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.features.params import Param
from dndsim.hooks.contexts import AttackDeclaredContext, TurnContext, Weapon
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Mastery, WeaponProperty

__all__ = ["BatteringRoots", "Tendrils"]


class Tendrils(Effect):
    """10 feet more reach with a Melee weapon that is Heavy or Versatile."""

    __slots__ = ()

    ID = "barbarian.world_tree.tendrils"

    def reach_bonus_ft(self, weapon: HeldWeapon) -> int:
        return 10 if _takes_root(weapon) else 0


class BatteringRoots(Feature):
    """Reach on the owner's turn, and a second mastery property on its hits."""

    __slots__ = ()

    ID = "barbarian.world_tree.battering_roots"
    CLASS = "Barbarian"
    SUBCLASS = "World Tree"
    LEVEL = 10
    PARAMS = (Param("mastery", "the property to activate", options=("push", "topple")),)
    SOURCE_REF = (
        "XPHB 56",
        "During your turn, your reach is 10 feet greater with any Melee weapon that "
        "has the Heavy or Versatile property, as tendrils of the World Tree extend "
        "from you. When you hit with such a weapon on your turn, you can activate "
        "the Push or Topple mastery property in addition to a different mastery "
        "property you're using with that weapon.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the property is chosen as the attack is declared, not once it has hit: "
        "`add_mastery()` is the declaration's alone; it does nothing on a miss, "
        "and `mastery.push` or `mastery.topple` still answers its own gate then "
        "(MASTERY-LATE)",
    )
    # No profile: no key is reach or a push, and the Prone that Topple leaves is
    # `mastery.topple`'s, which declares it.
    EXPECTATION = {
        # Topple's, on a weapon without it: the foe stands up on its own turn, so
        # the ally's one attack, with the foe's bonus and dice, has Advantage.
        "dealt": lambda at: _hit(at) * _fail(at) * _advantage(at),
    }

    @hook("on_turn_start")
    def reach(self, ctx: TurnContext) -> R:
        """ "During your turn, your reach is 10 feet greater"."""
        rest = Duration.until_end_of_current_turn()
        ctx.apply_effect(self.owner, Tendrils(self.owner, duration=rest))
        return R.APPLIED

    @hook("on_declare_attack", gate=ID)
    def second_mastery(self, ctx: AttackDeclaredContext) -> R:
        """Adds the property, beside a different one in use."""
        added = Mastery(ctx.choices["mastery"])
        weapon, used = ctx.weapon, ctx.masteries
        if weapon is None or not _takes_root(weapon) or added in used:
            return R.SKIPPED
        if not self.creature.on_own_turn:
            return R.SKIPPED
        if not any(uses(self.creature, ctx, mastery) for mastery in used):
            return R.SKIPPED
        ctx.add_mastery(added)
        return R.APPLIED


def _takes_root(weapon: Weapon) -> bool:
    heavy, versatile = WeaponProperty.HEAVY, WeaponProperty.VERSATILE
    return not weapon.ranged and (weapon.has(heavy) or weapon.has(versatile))


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    return float(7 + at.strength + at.proficiency - at.foe_saves["constitution"]) / 20


def _advantage(at: Any) -> float:
    """h - h * h more hits, and 39/400 for 1/20 of the Critical Hits' dice."""
    hit, dice = (21 - at.target_ac + at.foe_to_hit) / 20, 3.5 * at.foe_dice
    return float((dice + at.foe_flat) * hit * (1 - hit) + dice * 19 / 400)
