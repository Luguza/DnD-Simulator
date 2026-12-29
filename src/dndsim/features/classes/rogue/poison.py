"""The Poison effect of Cunning Strike (XPHB 129)."""

from typing import Any, ClassVar

from dndsim.conditions.poisoned import Poisoned
from dndsim.core.timeline import Duration
from dndsim.creatures.effects import RepeatSave
from dndsim.engine.saves import save_dc
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.cunning_strike import CunningStrike, forgo
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import Against, ForceSave, GiveEffect, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, SaveRepeat

__all__ = ["Poison"]


class Poison(Feature):
    """One Sneak Attack die for a Constitution save against Poisoned."""

    __slots__ = ()

    ID = "rogue.poison"
    CLASS = "Rogue"
    LEVEL = 5
    PARAMS = (Param("poison", "whether to add Poison, for 1d6", default="0"),)
    SOURCE_REF = (
        "XPHB 129",
        "Poison (Cost: 1d6). You add a toxin to your strike, forcing the target to "
        "make a Constitution saving throw. On a failed save, the target has the "
        "Poisoned condition for 1 minute. At the end of each of its turns, the "
        "Poisoned target repeats the save, ending the effect on itself on a "
        "success. To use this effect, you must have a Poisoner's Kit on your "
        "person. Cunning Strike. If a Cunning Strike effect requires a saving "
        "throw, the DC equals 8 plus your Dexterity modifier and Proficiency "
        "Bonus.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "The Poisoner's Kit is taken to be carried: a creature's equipment has no "
        "tools in it to look for (TOOL)",
    )
    # The die it costs is no key's: `damage_per_hit` is the enemy's here.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.minutes(1),
        save=lambda f: Save(
            Ability.CONSTITUTION, save_dc(f.creature, Ability.DEXTERITY)
        ),
        repeat=SaveRepeat.TURN_END,
    )
    EXPECTATION = {
        # 1d6 less, two on a Critical Hit.
        "dealt": lambda at: -3.5 * (_hit(at) + 1 / 20),
        "foe_save_failed": lambda at: _fail(at),
        # Disadvantage takes h - h * h of the foe's hits while it is Poisoned.
        "foe_hit": lambda at: _foe_hit(at) * (1 - _poisoned(at) * (1 - _foe_hit(at))),
    }

    @hook("on_hit", order=1, gate=CunningStrike.ID)
    def poison(self, ctx: HitContext) -> R:
        """Pays the die, and forces the save once the damage is dealt."""
        if not forgo(ctx, self.creature, "poison", dice=1):
            return R.SKIPPED
        ability, dc = Ability.CONSTITUTION, save_dc(self.creature, Ability.DEXTERITY)
        poisoned = Poisoned(
            ctx.defender,
            duration=Duration.minutes(1),
            caster=self.owner,
            repeat_save=RepeatSave(ability, dc, SaveRepeat.TURN_END),
        )
        save = ForceSave(
            (ctx.defender,),
            ability,
            dc,
            self.owner,
            against=Against(self.ID, Poisoned.CONDITIONS),
            on_failure=lambda target: (GiveEffect(target, poisoned),),
        )
        ctx.follow_up(save)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20


def _fail(at: Any) -> float:
    return float(7 + at.dexterity + at.proficiency - at.foe_saves["constitution"]) / 20


def _foe_hit(at: Any) -> float:
    return float(21 - at.own_ac + at.foe_to_hit) / 20


def _poisoned(at: Any) -> float:
    """How often the foe's turn finds it Poisoned, over all the rounds: by the
    hit just before it, or by an earlier one, each of which it has saved
    against on its own at the end of every turn since."""
    new = _hit(at) * _fail(at)
    clear, poisoned = 1.0, 0.0
    for turns in range(at.rounds):
        clear *= 1 - new * _fail(at) ** turns
        poisoned += 1 - clear
    return float(poisoned / at.rounds)
