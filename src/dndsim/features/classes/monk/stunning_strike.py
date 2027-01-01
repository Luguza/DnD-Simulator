"""Stunning Strike (XPHB 103). `staggered.py` is what a success leaves."""

from typing import Any

from dndsim.conditions.stunned import Stunned
from dndsim.core.timeline import Duration, Reset
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.features.base import Feature
from dndsim.features.classes.monk.focus import focus_dc, has_point, spend_point
from dndsim.features.classes.monk.monk_weapons import is_monk_weapon
from dndsim.features.classes.monk.staggered import Exposed, Staggered
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import (
    Against,
    Combatant,
    ForceSave,
    GiveEffect,
    HitContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["StunningStrike"]


class StunningStrike(Feature):
    """A Focus Point and a Constitution save on a hit, for the Stunned condition."""

    __slots__ = ()

    ID = "monk.stunning_strike"
    CLASS = "Monk"
    LEVEL = 5
    SOURCE_REF = (
        "XPHB 103, 101",
        "Once per turn when you hit a creature with a Monk weapon or an Unarmed "
        "Strike, you can expend 1 Focus Point to attempt a stunning strike. The target "
        "must make a Constitution saving throw. On a failed save, the target has the "
        "Stunned condition until the start of your next turn. On a successful save, "
        "the target's Speed is halved until the start of your next turn, and the next "
        "attack roll made against the target before then has Advantage. Martial Arts. "
        "Your practice of martial arts gives you mastery of combat styles that use "
        "your Unarmed Strike and Monk weapons, which are the following: Simple Melee "
        "Weapons. Martial Melee Weapons that have the Light property. Monk's Focus. "
        "Some features that use Focus Points require your target to make a saving "
        "throw. The save DC equals 8 plus your Wisdom modifier and Proficiency Bonus.",
    )
    # A success halves the Speed and gives one attack roll Advantage. The Strength and
    # Dexterity saves a Stunned creature fails are no key's.
    DEBUFF_PROFILE = Perturbation(
        action_denied=True,
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.CONSTITUTION, focus_dc(f.creature)),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # Either way the ally's one attack has Advantage: h - h * h more hits, and
        # 39/400 for 1/20 of the Critical Hits. It hits as the foe does.
        "dealt": lambda at: (
            _hit(at)
            * (
                (3.5 * at.foe_dice + at.foe_flat)
                * _foe_hit(at, at.target_ac)
                * (1 - _foe_hit(at, at.target_ac))
                + 3.5 * at.foe_dice * 19 / 400
            )
        ),
        # Stunned, the foe makes none of its two attacks on each of the two.
        "taken": lambda at: (
            -2
            * _hit(at)
            * _fail(at)
            * (
                (_foe_hit(at, at.own_ac) + _foe_hit(at, at.target_ac))
                * (3.5 * at.foe_dice + at.foe_flat)
                + 2 * 3.5 * at.foe_dice / 20
            )
        ),
    }

    @hook("on_hit", once_per=Reset.TURN, gate=ID)
    def stun(self, ctx: HitContext) -> R:
        """Expends the point, and forces the save once the attack is over; not on one
        the owner has Stunned already."""
        me, weapon, target = self.creature, ctx.weapon, ctx.defender
        if not isinstance(weapon, Weapon) or not isinstance(target, Creature):
            return R.SKIPPED
        if weapon != UNARMED_STRIKE and not is_monk_weapon(weapon):
            return R.SKIPPED
        if not has_point(me) or any(
            isinstance(held, Stunned) and held.caster is me for held in target.effects
        ):
            return R.SKIPPED
        spend_point(me)
        ctx.follow_up(
            ForceSave(
                (target,),
                Ability.CONSTITUTION,
                focus_dc(me),
                self.owner,
                against=Against(self.ID, Stunned.CONDITIONS),
                on_failure=lambda one: (GiveEffect(one, self._stunned(one)),),
                on_success=self._spared,
            )
        )
        return R.APPLIED

    def _until(self) -> Duration:
        return Duration.until_start_of_next_turn_of(self.owner.initiative)

    def _stunned(self, one: Combatant) -> Stunned:
        return Stunned(one, duration=self._until(), caster=self.owner)

    def _spared(self, one: Combatant) -> tuple[GiveEffect, ...]:
        until, by = self._until(), self.owner
        slowed = Staggered(one, duration=until, caster=by)
        exposed = Exposed(one, duration=until, charges=1, caster=by)
        return GiveEffect(one, slowed), GiveEffect(one, exposed)


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20


def _fail(at: Any) -> float:
    dc = 8 + at.wisdom + at.proficiency
    return float(dc - 1 - at.foe_saves["constitution"]) / 20
