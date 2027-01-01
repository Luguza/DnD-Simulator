"""Luck, the Halfling's trait (XPHB 193)."""

from typing import Any, ClassVar

from dndsim.features.base import Feature
from dndsim.hooks.contexts import (
    AttackRollContext,
    CheckResolvedContext,
    D20Roll,
    SaveResolvedContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.constants import NATURAL_ONE

__all__ = ["Luck"]


class Luck(Feature):
    """Rerolls a 1, on either die of a roll with Advantage too, before anything that
    spends something on the same roll. A Death Saving Throw and a Concentration save
    are saves, and Initiative is a check."""

    __slots__ = ()

    ID = "species.halfling.luck"
    SOURCE_REF = (
        "XPHB 193, 13",
        "When you roll a 1 on the d20 of a D20 Test, you can reroll the die, and you "
        "must use the new roll. Interactions with Rerolls. When you have Advantage "
        "or Disadvantage and something in the game lets you reroll or replace the "
        "d20, you can reroll or replace only one die, not both. You choose which one.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "a 1 that another feature's reroll turns up stands: `ctx.roll` tells whose "
        "reroll a 1 is only in the prose of `changes`, and the 1 of this one's own "
        "must be used (REROLLED)",
    )
    # No profile: no key is one roll made again.
    EXPECTATION = {
        # 1 in 20 attacks is made again.
        "hit": lambda at: _hit(at) * 21 / 20,
        "dealt": lambda at: (_hit(at) * (4.5 + at.strength) + 4.5 / 20) / 20,
    }

    @hook("on_attack_rolled", phase=Phase.EARLY)
    def attack(self, ctx: AttackRollContext) -> R:
        """An attack roll."""
        return _reroll(ctx.roll)

    @hook("on_save_resolved", phase=Phase.EARLY)
    def save(self, ctx: SaveResolvedContext) -> R:
        """A saving throw."""
        return _reroll(ctx.roll)

    @hook("on_check_resolved", phase=Phase.EARLY)
    def check(self, ctx: CheckResolvedContext) -> R:
        """An ability check."""
        return _reroll(ctx.roll)


def _reroll(roll: D20Roll) -> R:
    if NATURAL_ONE not in roll.dice:
        return R.SKIPPED
    roll.reroll()
    return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
