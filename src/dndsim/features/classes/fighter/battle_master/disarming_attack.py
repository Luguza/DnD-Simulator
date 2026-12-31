"""Disarming Attack, a Battle Master maneuver (XPHB 95)."""

from typing import Any

from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    maneuver_dc,
    use_maneuver,
)
from dndsim.features.params import Param
from dndsim.hooks.contexts import Against, Combatant, FollowUp, ForceSave, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["DisarmingAttack"]


class DisarmingAttack(Feature):
    """A Superiority Die of damage on a hit, and a Strength save against dropping one
    of the weapons held, the only objects there are to hold."""

    __slots__ = ()

    ID = "maneuver.disarming_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    PARAMS = (
        Param(
            "drops",
            "the hand whose weapon falls; the other's, when that one is empty",
            options=("main", "other"),
            default="main",
        ),
    )
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with an attack roll, you can expend one Superiority "
        "Die to attempt to disarm the target. Add the Superiority Die roll to the "
        "attack's damage roll. The target must succeed on a Strength saving throw or "
        "drop one object of your choice that it's holding, with the object landing in "
        "its space. Combat Superiority. You can use only one maneuver per attack. You "
        "have four Superiority Dice, which are d8. If a maneuver requires a saving "
        "throw, the DC equals 8 plus your Strength or Dexterity modifier (your "
        "choice) and Proficiency Bonus.",
    )
    # No profile: no key says what a creature holds.
    EXPECTATION = {
        # The trial's foe holds nothing it could drop.
        "foe_save_failed": lambda at: _fail(at),
        # 1d8, two on a Critical Hit.
        "dealt": lambda at: 4.5 * (_hit(at) + 1 / 20),
    }

    @hook("on_hit", gate=ID)
    def disarm(self, ctx: HitContext) -> R:
        """Adds the die, and forces the save once the damage is dealt."""
        me, main = self.creature, ctx.choices["drops"] == "main"
        die = use_maneuver(me)
        if die is None:
            return R.SKIPPED
        ctx.damage.add(dice=die)
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.STRENGTH,
                maneuver_dc(me),
                self.owner,
                against=Against(self.ID),
                on_failure=lambda target: _drop(target, main=main),
            )
        )
        return R.APPLIED


def _drop(target: Combatant, *, main: bool) -> tuple[FollowUp, ...]:
    """Drop one weapon `target` holds: the main hand's, or the other's."""
    if isinstance(target, Creature):
        other = 1 if main else 0
        kept = (target.weapon, target.off_hand)[other]
        if kept is None or len(target.held) < 2:
            target.drop_held()
        else:
            # `drop_held()` empties both hands.
            target.stow(other)
            target.drop_held()
            target.draw(kept, other)
    return ()


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, the better ability and proficiency."""
    better = max(at.strength, at.dexterity)
    return float(7 + better + at.proficiency - at.foe_saves["strength"]) / 20
