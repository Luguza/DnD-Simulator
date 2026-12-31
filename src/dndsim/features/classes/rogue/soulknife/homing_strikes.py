"""Homing Strikes (XPHB 136)."""

from typing import Any

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY
from dndsim.features.classes.rogue.soulknife.psychic_blades import BLADE
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount, MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.constants import NATURAL_ONE

__all__ = ["HomingStrikes"]


class HomingStrikes(Feature):
    """A Psionic Energy Die on an attack with a Psychic Blade that missed, kept
    if it still misses."""

    __slots__ = ("die",)

    ID = "rogue.soulknife.homing_strikes"
    CLASS = "Rogue"
    SUBCLASS = "Soulknife"
    LEVEL = 9
    SOURCE_REF = (
        "XPHB 136",
        "If you make an attack roll with your Psychic Blade and miss the target, "
        "you can roll one Psionic Energy Die and add the number rolled to the "
        "attack roll. If this causes the attack to hit, the die is expended.",
    )
    # On a miss alone, which comes to the same: a hit needs none of it.
    BUFF_PROFILE = Perturbation(to_hit=lambda f: Amount(f.die))
    EXPECTATION = {
        "hit": lambda at: _hit(at) + _turned(at),
        # The blade's 1d6 and Dexterity; no Critical Hit is among them.
        "dealt": lambda at: _turned(at) * (3.5 + at.dexterity),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.die = self.table_dice("Die Size")

    # PHASE: it is spent on a miss, which a bonus given for free may yet undo.
    @hook("on_miss", phase=Phase.LATE, gate=ID)
    def home(self, ctx: MissContext) -> R:
        """Adds the die, unless none of its faces would make the attack hit."""
        me, roll, weapon = self.creature, ctx.roll, ctx.weapon
        if weapon is None or weapon.name != BLADE or ctx.outcome.is_hit:
            return R.SKIPPED
        ac = ctx.defender.armour_class + ctx.attack.ac_bonus.flat_total
        if roll.natural == NATURAL_ONE or not 0 < ac - roll.total <= self.die.sides:
            return R.SKIPPED
        if not me.resources.can_spend(ENERGY):
            return R.SKIPPED
        roll.add(dice=self.die)
        if roll.outcome.is_hit:
            me.resources.spend(ENERGY)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20


def _turned(at: Any) -> float:
    """How often a d20 of 2 or more that is short by 1 to 8 is made up by a d8,
    the die of levels 5 to 10."""
    needed = at.target_ac - at.dexterity - at.proficiency
    short = [needed - d20 for d20 in range(2, 21)]
    return float(sum((9 - by) / 8 for by in short if 1 <= by <= 8) / 20)
