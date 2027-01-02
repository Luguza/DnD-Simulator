"""Flurry of Healing and Harm (XPHB 104): "When you use Flurry of Blows, you can replace
each of the Unarmed Strikes with a use of Hand of Healing without expending Focus Points
for the healing. In addition, when you make an Unarmed Strike with Flurry of Blows and
deal damage, you can use Hand of Harm with that strike without expending a Focus Point
for Hand of Harm. You can still use Hand of Harm only once per turn. You can use these
benefits a total number of times equal to your Wisdom modifier (minimum of once). You
regain all expended uses when you finish a Long Rest."

The Monk of `monk_fixtures.py` at level 11: proficiency +4, so an 11 hits AC 15, for 1;
a d10 and +2 from Wisdom, so two uses; eleven Focus Points. The first strike replaced is
Hand of Healing's own, and one use is for all the others of one Flurry. Hand of Harm
rolls on the world's script.
"""

from collections.abc import Iterable
from typing import Any

import pytest

from dndsim.apl.apl import Entry
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.world import World
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.heightened_focus import HeightenedFocus
from dndsim.features.classes.monk.mercy.flurry_of_healing_and_harm import (
    FlurryOfHealingAndHarm,
)
from dndsim.features.classes.monk.mercy.hand_of_harm import HandOfHarm
from dndsim.features.classes.monk.mercy.hand_of_healing import HandOfHealing
from dndsim.features.classes.monk.mercy.lay_hand import HealingFlurry
from dndsim.rules.enums import RecoveryTrigger
from golden_harness import Strike
from monk_fixtures import ALLIES, fight, monk, one, points, take

ALL = (FlurryOfBlows, HandOfHealing, HandOfHarm, FlurryOfHealingAndHarm)


def flurrying(
    *more: Any,
    rolls: Iterable[int] = (),
    wisdom: int = 14,
    entries: Iterable[Entry] | None = None,
) -> tuple[World, Creature, Creature, Creature]:
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    hero = monk(level=11, wisdom=wisdom)
    world, hero, foe = fight(
        *ALL, *more, hero=hero, allies=[ally], rolls=rolls, entries=entries
    )
    ally.hp = 20
    return world, hero, ally, foe


def uses(hero: Creature) -> int:
    return hero.resources[FlurryOfHealingAndHarm.ID].current


def test_both_strikes_replaced_for_one_use() -> None:
    world, hero, ally, foe = flurrying()
    assert take(world, hero, HealingFlurry.ID, [5, 9], heals="2")
    # 20 + (5 + 2) + (9 + 2).
    assert (ally.hp, foe.hp) == (38, 60)
    # 11 - 1 for the Flurry, and 2 - 1.
    assert (points(hero), uses(hero)) == (10, 1)


def test_and_the_third_for_the_same() -> None:
    world, hero, ally, _ = flurrying(HeightenedFocus)
    take(world, hero, HealingFlurry.ID, [5, 9, 1], heals="3")
    # 20 + 7 + 11 + 3.
    assert (ally.hp, uses(hero)) == (41, 1)


def test_one_replaced_expends_none() -> None:
    world, hero, ally, foe = flurrying(entries=[])
    take(world, hero, HealingFlurry.ID, [5, 11])
    # 20 + 7, 60 - 1, and both uses.
    assert (ally.hp, foe.hp, uses(hero)) == (27, 59, 2)


def test_no_more_than_the_uses() -> None:
    world, hero, ally, foe = flurrying(entries=[], wisdom=10)
    # A modifier of 0 is one use, and adds nothing.
    take(world, hero, HealingFlurry.ID, [5, 9], heals="2")
    assert (ally.hp, uses(hero)) == (34, 0)  # 20 + 5 + 9
    hero.economy.turn_started(hero.speed_ft)
    take(world, hero, HealingFlurry.ID, [5, 11], heals="2")
    # 34 + 5, and 60 - 1.
    assert (ally.hp, foe.hp) == (39, 59)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert uses(hero) == 1  # all of it


def test_hand_of_harm_for_a_use_once_a_turn() -> None:
    world, hero, _, foe = flurrying(rolls=[6])
    take(world, hero, FlurryOfBlows.ID, [11, 11])
    # 60 - 1 - (6 + 2) - 1; 11 - 1 and 2 - 1.
    assert (foe.hp, points(hero), uses(hero)) == (50, 10, 1)


@pytest.mark.parametrize("case", ["kept", "none left"])
def test_else_for_a_point(case: str) -> None:
    free = "False" if case == "kept" else "True"
    rows = [Entry(HandOfHarm.ID, with_=(("free", free),))]
    world, hero, _, foe = flurrying(rolls=[6], entries=rows)
    if case == "none left":
        hero.resources.spend(FlurryOfHealingAndHarm.ID, 2)
    take(world, hero, FlurryOfBlows.ID, [11, 11])
    # 60 - 1 - 8 - 1, and 11 - 1 - 1.
    assert (foe.hp, points(hero)) == (50, 9)
    left = 2 if case == "kept" else 0
    # Neither spends one of the two.
    assert uses(hero) == left


def test_a_strike_of_no_flurry_takes_a_point(strike: Strike) -> None:
    _, hero, _, foe = flurrying(rolls=[6])
    strike(hero, foe, [11], weapon=UNARMED_STRIKE)
    # 11 - 1, and both uses.
    assert (points(hero), uses(hero)) == (10, 2)
