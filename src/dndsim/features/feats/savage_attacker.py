"""Savage Attacker, an Origin feat (XPHB 201)."""

from itertools import product
from typing import Any

from dndsim.core.timeline import Reset
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import Feature
from dndsim.hooks.contexts import DamageRolledContext
from dndsim.hooks.decorator import R, hook

__all__ = ["SavageAttacker"]


class SavageAttacker(Feature):
    """The better of two rolls of the weapon's dice, on the turn's first hit with
    a weapon that has any; an Unarmed Strike is no weapon."""

    __slots__ = ()

    ID = "feat.savage_attacker"
    SOURCE_REF = (
        "XPHB 201",
        "You've trained to deal particularly damaging strikes. Once per turn when "
        "you hit a target with a weapon, you can roll the weapon's damage dice twice "
        "and use either roll against the target.",
    )
    # No profile: it is a rider on a single hit.
    EXPECTATION = {
        # The turn's one attack, with the trial's greatsword: 2d6, 4d6 on a
        # Critical Hit.
        "dealt": lambda at: (_hit(at) - 1 / 20) * _gain(2) + 1 / 20 * _gain(4),
    }

    @hook("on_damage_rolled", once_per=Reset.TURN)
    def savage(self, ctx: DamageRolledContext) -> R:
        """Rolls the weapon's dice again and keeps the higher total."""
        part = ctx.thrown.weapon
        if ctx.weapon is None or ctx.weapon == UNARMED_STRIKE:
            return R.SKIPPED
        if part is None or part.dice is None:
            return R.SKIPPED
        ctx.thrown.roll_twice(part)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _gain(dice: int) -> float:
    """How much more the better of two rolls of `dice` d6 is, on the average."""
    totals = [sum(faces) for faces in product(range(1, 7), repeat=dice)]
    # E[max] is the sum over n of P(max >= n).
    better = sum(
        1 - (sum(total < n for total in totals) / len(totals)) ** 2
        for n in range(1, 6 * dice + 1)
    )
    return better - 3.5 * dice
