"""Topple, a weapon mastery property (XPHB 214)."""

from typing import Any

from dndsim.conditions.prone import Prone
from dndsim.core.timeline import Duration
from dndsim.engine.saves import save_dc
from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import Against, ForceSave, GiveEffect, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, Mastery

__all__ = ["Topple"]


class Topple(Feature):
    """A Constitution save against Prone on a hit."""

    __slots__ = ()

    ID = "mastery.topple"
    SOURCE_REF = (
        "XPHB 214",
        "If you hit a creature with this weapon, you can force the creature to make "
        "a Constitution saving throw (DC 8 plus the ability modifier used to make "
        "the attack roll and your Proficiency Bonus). On a failed save, the "
        "creature has the Prone condition.",
    )
    # Prone lasts until the target stands up, which no key says: until your next
    # turn, for one that stands on its own. `advantage_against` is for attackers
    # within 5 feet; those farther off have Disadvantage, which no key says
    # either. Its own attacks have Disadvantage only while it does not stand, so
    # that is not claimed. The DC is a Strength attack's, as a weapon with this
    # property makes unless a feature lets it use another ability.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(
            Ability.CONSTITUTION, save_dc(f.creature, Ability.STRENGTH)
        ),
    )
    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # The foe stands up on its own turn, so only the ally's one attack, with
        # the foe's bonus and dice, has Advantage.
        "dealt": lambda at: (
            _hit(at)
            * _fail(at)
            * _gain(
                (21 - at.target_ac + at.foe_to_hit) / 20,
                3.5 * at.foe_dice,
                at.foe_flat,
            )
        ),
    }

    @hook("on_hit", gate=ID)
    def topple(self, ctx: HitContext) -> R:
        """Forces the save once the damage is dealt."""
        if not uses(self.creature, ctx.attack, Mastery.TOPPLE):
            return R.SKIPPED
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.CONSTITUTION,
                save_dc(self.creature, ctx.attack.ability),
                self.owner,
                against=Against(self.ID, Prone.CONDITIONS),
                on_failure=lambda target: (GiveEffect(target, Prone(target)),),
            )
        )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _fail(at: Any) -> float:
    return float(7 + at.strength + at.proficiency - at.foe_saves["constitution"]) / 20


def _gain(hit: float, dice: float, flat: float) -> float:
    """What Advantage adds to an attack: h - h * h of its hits, and 39/400 for
    1/20 of its Critical Hits' second dice."""
    return (dice + flat) * hit * (1 - hit) + dice * 19 / 400
