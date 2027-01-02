"""The Luck Points of the Lucky feat (XPHB 201)."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.hooks.contexts import D20TestContext
from dndsim.hooks.decorator import R
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["LUCK", "give_advantage", "impose_disadvantage", "luck_points"]

LUCK: Final = "feat.lucky"
"""The key of the pool, and the source of what a point buys."""


def luck_points(maximum: int) -> ResourceSpec:
    """`maximum` points, all back after a Long Rest."""
    rest = (Recovery(RecoveryTrigger.LONG_REST, ALL),)
    return ResourceSpec(LUCK, "Luck Points", maximum, rest)


def give_advantage(owner: Creature, test: D20TestContext) -> R:
    """Spend a point on Advantage, unless the roll has some already, cancelled or
    not."""
    # One that was taken away is still among them, and the point is kept then too.
    if test.advantage_sources or not owner.resources.can_spend(LUCK):
        return R.SKIPPED
    owner.resources.spend(LUCK)
    test.grant_advantage(LUCK)
    return R.APPLIED


def impose_disadvantage(owner: Creature, test: D20TestContext) -> R:
    """Spend a point on Disadvantage, unless the roll has some already, cancelled or
    not."""
    if test.disadvantage_sources or not owner.resources.can_spend(LUCK):
        return R.SKIPPED
    owner.resources.spend(LUCK)
    test.impose_disadvantage(LUCK)
    return R.APPLIED
