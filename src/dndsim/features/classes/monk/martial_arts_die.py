"""Martial Arts Die, a benefit of Martial Arts (XPHB 101)."""

from typing import Any

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.monk_weapons import fights_as_a_monk, is_monk_weapon
from dndsim.features.feats.unarmed_damage import strike_with
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount, DamageRollContext
from dndsim.hooks.decorator import R, hook

__all__ = ["MartialArtsDie"]


class MartialArtsDie(Feature):
    """The Martial Arts column's die for an Unarmed Strike or a Monk weapon, where
    it is the better one."""

    __slots__ = ("dice",)

    ID = "monk.martial_arts_die"
    CLASS = "Monk"
    SOURCE_REF = (
        "XPHB 101",
        "You can roll 1d6 in place of the normal damage of your Unarmed Strike or "
        "Monk weapons. This die changes as you gain Monk levels, as shown in the "
        "Martial Arts column of the Monk Features table. Martial Arts. You gain the "
        "following benefits while you are unarmed or wielding only Monk weapons and "
        "you aren't wearing armor or wielding a Shield.",
    )
    # The die in the place of the normal 1, with an Unarmed Strike alone; no key says
    # one die in the place of another, as with a Monk weapon.
    BUFF_PROFILE = Perturbation(damage_per_hit=lambda f: Amount(f.dice, -1))
    EXPECTATION = {
        # The die for an Unarmed Strike's 1, and a second on a Critical Hit.
        "dealt": lambda at: (
            (_die(at) - 1) * (21 - at.target_ac + at.strength + at.proficiency) / 20
            + _die(at) / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = self.table_dice("Martial Arts")

    @hook("on_damage_roll")
    def roll_it(self, ctx: DamageRollContext) -> R:
        """Puts the die in the place of a lesser one, and keeps the modifier."""
        weapon, part = ctx.weapon, ctx.damage.weapon
        if not fights_as_a_monk(self.creature):
            return R.SKIPPED
        if weapon == UNARMED_STRIKE:
            better = strike_with(self.creature, ctx, self.dice)
            return R.APPLIED if better else R.SKIPPED
        if not isinstance(weapon, Weapon) or not is_monk_weapon(weapon):
            return R.SKIPPED
        if part is None or part.dice is None:
            return R.SKIPPED
        # Twice the average of each.
        normal = part.dice.count * (part.dice.sides + 1)
        if self.dice.count * (self.dice.sides + 1) <= normal:
            return R.SKIPPED
        ctx.damage.replace(part, dice=self.dice, flat=part.flat)
        return R.APPLIED


def _die(at: Any) -> float:
    """1d6, 1d8 from level 5 and 1d10 from 11, on the average."""
    return float(3.5 + (at.level >= 5) + (at.level >= 11))
