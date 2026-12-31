"""Precision Attack, a Battle Master maneuver (XPHB 95)."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    superiority_die,
    use_maneuver,
)
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount, MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.constants import NATURAL_ONE

__all__ = ["PrecisionAttack"]


class PrecisionAttack(Feature):
    """A Superiority Die on an attack roll that missed."""

    __slots__ = ()

    ID = "maneuver.precision_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    PARAMS = (
        Param(
            "short",
            "the most the roll may be below the Armor Class; one the die cannot make "
            "up never has it",
            default="10",
        ),
    )
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you miss with an attack roll, you can expend one Superiority Die, roll "
        "that die, and add it to the attack roll, potentially causing the attack to "
        "hit. Combat Superiority. You can use only one maneuver per attack. You have "
        "four Superiority Dice, which are d8.",
    )
    # On a miss alone, which comes to the same: a hit needs none of it.
    BUFF_PROFILE = Perturbation(to_hit=lambda f: Amount(superiority_die(f.creature)))
    EXPECTATION = {
        "hit": lambda at: _hit(at) + _turned(at),
        # No Critical Hit among them: the trial's greatsword deals 2d6 and Strength.
        "dealt": lambda at: _turned(at) * (7 + at.strength),
    }

    # PHASE: it is spent on a miss, which a bonus given for free may yet undo.
    @hook("on_miss", phase=Phase.LATE, gate=ID)
    def correct(self, ctx: MissContext) -> R:
        """Adds the die, unless none of its faces would make the attack hit."""
        me, roll = self.creature, ctx.roll
        ac = ctx.defender.armour_class + ctx.attack.ac_bonus.flat_total
        most = min(int(ctx.choices["short"]), superiority_die(me).sides)
        if ctx.outcome.is_hit or roll.natural == NATURAL_ONE:
            return R.SKIPPED
        if not 0 < ac - roll.total <= most:
            return R.SKIPPED
        die = use_maneuver(me)
        if die is None:
            return R.SKIPPED
        roll.add(dice=die)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _turned(at: Any) -> float:
    """How often a d20 of 2 or more that is short by 1 to 8 is made up by a d8."""
    needed = at.target_ac - at.strength - at.proficiency
    short = [needed - d20 for d20 in range(2, 21)]
    return float(sum((9 - by) / 8 for by in short if 1 <= by <= 8) / 20)
