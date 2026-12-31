"""Menacing Attack, a Battle Master maneuver (XPHB 95)."""

from typing import Any

from dndsim.conditions.frightened import Frightened
from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    maneuver_dc,
    use_maneuver,
)
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import Against, ForceSave, GiveEffect, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["MenacingAttack"]


class MenacingAttack(Feature):
    """A Superiority Die of damage on a hit, and a Wisdom save against Frightened."""

    __slots__ = ()

    ID = "maneuver.menacing_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with an attack roll, you can expend one Superiority "
        "Die to attempt to frighten the target. Add the Superiority Die to the "
        "attack's damage roll. The target must succeed on a Wisdom saving throw or "
        "have the Frightened condition until the end of your next turn. Combat "
        "Superiority. You can use only one maneuver per attack. You have four "
        "Superiority Dice, which are d8. If a maneuver requires a saving throw, the "
        "DC equals 8 plus your Strength or Dexterity modifier (your choice) and "
        "Proficiency Bonus.",
    )
    # Only while the target sees the owner, and it cannot come closer: no key says
    # either, nor the die on the one hit.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=lambda f: Duration.until_end_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.WISDOM, maneuver_dc(f.creature)),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # 1d8, two on a Critical Hit.
        "dealt": lambda at: 4.5 * (_hit(at) + 1 / 20),
        # Disadvantage takes h - h * h of the foe's hits on its one turn before the end
        # of the owner's next, on which it attacks the owner and the ally twice each.
        "foe_hit": lambda at: (
            _foe_hit(at, at.own_ac)
            * (1 - _hit(at) * _fail(at) * (1 - _foe_hit(at, at.own_ac)))
        ),
        "taken": lambda at: (
            -2
            * _hit(at)
            * _fail(at)
            * (_kept_off(at, at.own_ac) + _kept_off(at, at.target_ac))
        ),
    }

    @hook("on_hit", gate=ID)
    def menace(self, ctx: HitContext) -> R:
        """Adds the die, and forces the save once the damage is dealt."""
        me = self.creature
        die = use_maneuver(me)
        if die is None:
            return R.SKIPPED
        ctx.damage.add(dice=die)
        until = Duration.until_end_of_next_turn_of(me.initiative)
        afraid = Frightened(ctx.defender, duration=until, caster=self.owner)
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.WISDOM,
                maneuver_dc(me),
                self.owner,
                against=Against(self.ID, Frightened.CONDITIONS),
                on_failure=lambda target: (GiveEffect(target, afraid),),
            )
        )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, the better ability and proficiency."""
    better = max(at.strength, at.dexterity)
    return float(7 + better + at.proficiency - at.foe_saves["wisdom"]) / 20


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20


def _kept_off(at: Any, ac: int) -> float:
    """What Disadvantage takes from one attack's damage: h - h * h of its hits, and
    the second dice of 1/20 - 1/400 Critical Hits."""
    hit, dice = _foe_hit(at, ac), 3.5 * at.foe_dice
    return float(hit * (1 - hit) * (dice + at.foe_flat) + dice * 19 / 400)
