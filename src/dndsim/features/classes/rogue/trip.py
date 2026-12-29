"""The Trip effect of Cunning Strike (XPHB 129)."""

from typing import Any

from dndsim.conditions.prone import Prone
from dndsim.core.timeline import Duration
from dndsim.engine.saves import save_dc
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.cunning_strike import CunningStrike, forgo
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import Against, ForceSave, GiveEffect, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import SIZE_ORDER
from dndsim.rules.enums import Ability, Size

__all__ = ["Trip"]


class Trip(Feature):
    """One Sneak Attack die for a Dexterity save against Prone."""

    __slots__ = ()

    ID = "rogue.trip"
    CLASS = "Rogue"
    LEVEL = 5
    PARAMS = (Param("trip", "whether to add Trip, for 1d6", default="0"),)
    SOURCE_REF = (
        "XPHB 129",
        "Trip (Cost: 1d6). If the target is Large or smaller, it must succeed on a "
        "Dexterity saving throw or have the Prone condition. Cunning Strike. If a "
        "Cunning Strike effect requires a saving throw, the DC equals 8 plus your "
        "Dexterity modifier and Proficiency Bonus.",
    )
    # Prone lasts until the target stands up, which no key says: at most until
    # your next turn, for one that can. `advantage_against` is for attackers
    # within 5 feet; those farther off have Disadvantage, which no key says
    # either, nor the die it costs. Its own attacks have Disadvantage only
    # while it does not stand, so that is not claimed.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
        save=lambda f: Save(Ability.DEXTERITY, save_dc(f.creature, Ability.DEXTERITY)),
    )

    EXPECTATION = {
        "foe_save_failed": lambda at: _fail(at),
        # Nobody stands up in a trial, so a foe once Prone stays so, and the hits
        # on it have Advantage: the owner's from the next turn on, the ally's
        # (1d20 + 7 for 2d6 + 3, as the foe's) from this one. 1d6 less throughout.
        "dealt": lambda at: (
            -3.5 * (_hit(at) + 1 / 20)
            + _prone(at, 0) * _gain(_hit(at), _dice(at), at.dexterity)
            + _prone(at, 1)
            * _gain((21 - at.target_ac + at.foe_to_hit) / 20, 7, at.foe_flat)
        ),
    }

    @hook("on_hit", order=1, gate=CunningStrike.ID)
    def trip(self, ctx: HitContext) -> R:
        """Pays the die, and forces the save once the damage is dealt. A target
        too large costs none."""
        if SIZE_ORDER[ctx.defender.size] > SIZE_ORDER[Size.LARGE]:
            return R.SKIPPED
        if not forgo(ctx, self.creature, "trip", dice=1):
            return R.SKIPPED
        ctx.follow_up(
            ForceSave(
                (ctx.defender,),
                Ability.DEXTERITY,
                save_dc(self.creature, Ability.DEXTERITY),
                self.owner,
                against=Against(self.ID, Prone.CONDITIONS),
                on_failure=lambda target: (GiveEffect(target, Prone(target)),),
            )
        )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20


def _fail(at: Any) -> float:
    return float(7 + at.dexterity + at.proficiency - at.foe_saves["dexterity"]) / 20


def _dice(at: Any) -> float:
    """A Rapier's 1d8, and the Sneak Attack dice but the one forgone."""
    return float(4.5 + 3.5 * ((at.level + 1) // 2 - 1))


def _prone(at: Any, after: int) -> float:
    """How often the foe is Prone before the owner's attack, or `after` it, over
    all the rounds."""
    up = 1 - _hit(at) * _fail(at)
    return float(1 - up**after * (1 - up**at.rounds) / (1 - up) / at.rounds)


def _gain(hit: float, dice: float, flat: float) -> float:
    """What Advantage adds to an attack: h - h * h of its hits, and 39/400 for
    1/20 of its Critical Hits' second dice."""
    return (dice + flat) * hit * (1 - hit) + dice * 19 / 400
