"""Assassinate (XPHB 134)."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackDeclaredContext, HitContext, InitiativeContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Assassinate"]


class Assassinate(Feature):
    """Advantage on Initiative; in the first round, Advantage against whoever
    has taken no turn, and damage equal to the Rogue's level on each Sneak
    Attack."""

    __slots__ = ()

    ID = "rogue.assassin.assassinate"
    CLASS = "Rogue"
    SUBCLASS = "Assassin"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 134",
        "You're adept at ambushing a target, granting you the following benefits. "
        "Initiative. You have Advantage on Initiative rolls. Surprising Strikes. "
        "During the first round of each combat, you have Advantage on attack rolls "
        "against any creature that hasn't taken a turn. If your Sneak Attack hits "
        "any target during that round, the target takes extra damage of the "
        "weapon's type equal to your Rogue level.",
    )
    # In the first round, against a creature that has taken no turn. The extra
    # damage is a rider on a Sneak Attack, which no key says.
    BUFF_PROFILE = Perturbation(advantage=True)
    EXPECTATION = {
        "hit": lambda at: _hit(at) + _gain(at) / at.rounds,
        # In the first round alone: what a Rapier's 1d8 and Dexterity and Sneak
        # Attack's d6s deal on the hits Advantage gains, m - m * m of them, a
        # second roll of the dice on the Critical Hits gained, 39/400 for 1/20,
        # and the level on every hit.
        "dealt": lambda at: (
            (
                (_dice(at) + at.dexterity) * _gain(at)
                + _dice(at) * 19 / 400
                + at.level * (_hit(at) + _gain(at))
            )
            / at.rounds
        ),
    }

    @hook("on_initiative_roll")
    def initiative(self, ctx: InitiativeContext) -> R:
        """Grants the Advantage on Initiative."""
        ctx.grant_advantage(self.ID)
        return R.APPLIED

    @hook("on_declare_attack")
    def ambush(self, ctx: AttackDeclaredContext) -> R:
        """Grants it on an attack in the first round against a creature that has
        taken no turn."""
        if not self._first_round or ctx.defender.has_taken_turn:
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED

    @hook("on_hit", order=1)
    def strike(self, ctx: HitContext) -> R:
        """Adds the level to a hit that Sneak Attack is dealt on."""
        dealt = any(part.source == SneakAttack.ID for part in ctx.damage.parts)
        if not self._first_round or not dealt:
            return R.SKIPPED
        ctx.damage.add(flat=self.creature.level)
        return R.APPLIED

    @property
    def _first_round(self) -> bool:
        return self.creature.effects.now.round == 1


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20


def _gain(at: Any) -> float:
    return _hit(at) * (1 - _hit(at))


def _dice(at: Any) -> float:
    return float(4.5 + 3.5 * ((at.level + 1) // 2))
