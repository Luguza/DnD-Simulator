"""Pushing Attack, a Battle Master maneuver (XPHB 95)."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    maneuver_dc,
    use_maneuver,
)
from dndsim.features.params import Param
from dndsim.hooks.contexts import Against, ForceSave, HitContext, Push
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import CELL_SIZE_FT, SIZE_ORDER
from dndsim.rules.enums import Ability, Size

__all__ = ["PushingAttack"]


class PushingAttack(Feature):
    """A Superiority Die of damage on a hit, and a Strength save against a push."""

    __slots__ = ()

    ID = "maneuver.pushing_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    PARAMS = (Param("feet", "how far to push, up to 15 feet", default="15"),)
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with an attack roll using a weapon or an Unarmed "
        "Strike, you can expend one Superiority Die to attempt to drive the target "
        "back. Add the Superiority Die to the attack's damage roll. If the target is "
        "Large or smaller, it must succeed on a Strength saving throw or be pushed up "
        "to 15 feet directly away from you. Combat Superiority. You can use only one "
        "maneuver per attack. You have four Superiority Dice, which are d8. If a "
        "maneuver requires a saving throw, the DC equals 8 plus your Strength or "
        "Dexterity modifier (your choice) and Proficiency Bonus.",
    )
    # No profile: no key says where a creature stands.
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # 1d8, two on a Critical Hit.
        "dealt": lambda at: 4.5 * (_hit(at) + 1 / 20),
    }

    @hook("on_hit", gate=ID)
    def push(self, ctx: HitContext) -> R:
        """Adds the die, and forces the save once the damage is dealt. A target too
        large takes the die and makes none."""
        me, feet = self.creature, min(int(ctx.choices["feet"]), 15)
        die = None if ctx.weapon is None else use_maneuver(me)
        if die is None:
            return R.SKIPPED
        ctx.damage.add(dice=die)
        if SIZE_ORDER[ctx.defender.size] <= SIZE_ORDER[Size.LARGE]:
            ctx.follow_up(
                ForceSave(
                    (ctx.defender,),
                    Ability.STRENGTH,
                    maneuver_dc(me),
                    self.owner,
                    against=Against(self.ID),
                    on_failure=lambda target: (
                        (Push(target, me, feet),) if feet >= CELL_SIZE_FT else ()
                    ),
                )
            )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, the better ability and proficiency."""
    better = max(at.strength, at.dexterity)
    return float(7 + better + at.proficiency - at.foe_saves["strength"]) / 20
