"""Trip Attack, a Battle Master maneuver (XPHB 95)."""

from typing import Any

from dndsim.conditions.prone import Prone
from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    maneuver_dc,
    use_maneuver,
)
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import Against, ForceSave, GiveEffect, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import SIZE_ORDER
from dndsim.rules.enums import Ability, Size

__all__ = ["TripAttack"]


class TripAttack(Feature):
    """A Superiority Die of damage on a hit, and a Strength save against Prone."""

    __slots__ = ()

    ID = "maneuver.trip_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with an attack roll using a weapon or an Unarmed "
        "Strike, you can expend one Superiority Die and add the die to the attack's "
        "damage roll. If the target is Large or smaller, it must succeed on a "
        "Strength saving throw or have the Prone condition. Combat Superiority. You "
        "can use only one maneuver per attack. You have four Superiority Dice, which "
        "are d8. If a maneuver requires a saving throw, the DC equals 8 plus your "
        "Strength or Dexterity modifier (your choice) and Proficiency Bonus.",
    )
    # Prone lasts until the target stands up, which no key says: until your next
    # turn, for one that stands on its own. `advantage_against` is for attackers
    # within 5 feet; those farther off have Disadvantage, which no key says either,
    # nor the die on the one hit. Its own attacks have Disadvantage only while it
    # does not stand, so that is not claimed.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.STRENGTH, maneuver_dc(f.creature)),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # 1d8, two on a Critical Hit. The foe stands up on its own turn, so only the
        # ally's one attack, with the foe's bonus and dice, has Advantage.
        "dealt": lambda at: (
            4.5 * (_hit(at) + 1 / 20) + _hit(at) * _fail(at) * _gain(at)
        ),
    }

    @hook("on_hit", gate=ID)
    def trip(self, ctx: HitContext) -> R:
        """Adds the die, and forces the save once the damage is dealt. A target too
        large takes the die and makes none."""
        me = self.creature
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
                    against=Against(self.ID, Prone.CONDITIONS),
                    on_failure=lambda target: (GiveEffect(target, Prone(target)),),
                )
            )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, the better ability and proficiency."""
    better = max(at.strength, at.dexterity)
    return float(7 + better + at.proficiency - at.foe_saves["strength"]) / 20


def _gain(at: Any) -> float:
    """What Advantage adds to the ally's attack: h - h * h of its hits, and 39/400
    for 1/20 of its Critical Hits' second dice."""
    hit, dice = (21 - at.target_ac + at.foe_to_hit) / 20, 3.5 * at.foe_dice
    return float((dice + at.foe_flat) * hit * (1 - hit) + dice * 19 / 400)
