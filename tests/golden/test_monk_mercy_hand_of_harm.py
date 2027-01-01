"""Hand of Harm (XPHB 104): "Once per turn when you hit a creature with an Unarmed
Strike and deal damage, you can expend 1 Focus Point to deal extra Necrotic damage equal
to one roll of your Martial Arts die plus your Wisdom modifier."

The Monk of `monk_fixtures.py`, without Martial Arts: +3 to hit, so a 12 hits AC 15, for
1 + 0; a d8 and +2 for the Necrotic damage, on the world's script; five Focus Points.
The foe has 60 hit points.
"""

from collections.abc import Iterable
from typing import Any

import pytest

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.world import World
from dndsim.features.classes.monk.mercy.hand_of_harm import HandOfHarm
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import Immune, Resists
from monk_fixtures import begin, fight, one, points
from weapon_fixtures import QUARTERSTAFF


def harming(rolls: Iterable[int] = (), **more: Any) -> tuple[World, Creature, Creature]:
    return fight(HandOfHarm, rolls=rolls, **more)


def punch(strike: Strike, hero: Creature, foe: Creature, d20: int) -> None:
    strike(hero, foe, [d20], weapon=UNARMED_STRIKE)


def test_a_hit_deals_the_die_and_wisdom_for_a_point(strike: Strike) -> None:
    _, hero, foe = harming([5])
    punch(strike, hero, foe, 12)
    # 60 - 1 - (5 + 2), and 5 - 1.
    assert (foe.hp, points(hero)) == (52, 4)


def test_a_critical_hit_rolls_two_dice(strike: Strike) -> None:
    _, hero, foe = harming([3, 4])
    punch(strike, hero, foe, 20)
    # 60 - 1 - (3 + 4 + 2).
    assert foe.hp == 50


def test_it_is_necrotic(strike: Strike) -> None:
    _, hero, foe = harming([5])
    foe.attach(Resists(foe, DamageType.NECROTIC))
    punch(strike, hero, foe, 12)
    # 60 - 1 - 7 // 2.
    assert foe.hp == 56


def test_once_a_turn_and_again_on_another_s(strike: Strike) -> None:
    world, hero, foe = harming([5, 6])
    punch(strike, hero, foe, 12)
    punch(strike, hero, foe, 12)
    # 60 - 1 - 7 - 1.
    assert (foe.hp, points(hero)) == (51, 4)
    begin(world, foe, 1)
    punch(strike, hero, foe, 12)
    # 51 - 1 - (6 + 2), and 5 - 2.
    assert (foe.hp, points(hero)) == (42, 3)


@pytest.mark.parametrize("case", ["miss", "weapon", "no point", "declined", "immune"])
def test_nothing_is_spent_otherwise(strike: Strike, case: str) -> None:
    _, hero, foe = harming(entries=[] if case == "declined" else None)
    if case == "no point":
        hero.resources.spend("monk.monks_focus", 5)
    if case == "immune":
        foe.attach(Immune(foe, DamageType.BLUDGEONING))
    before = points(hero)
    if case == "weapon":
        # +3 to hit, for 1d6 + 0.
        strike(hero, foe, [12, 4], weapon=QUARTERSTAFF)
    else:
        # 11 + 3 = 14 misses.
        punch(strike, hero, foe, 11 if case == "miss" else 12)
    assert points(hero) == before
    left = {"miss": 60, "immune": 60, "weapon": 56}.get(case, 59)
    # 60 - 4 with the staff, and 60 - 1 for a strike that lands.
    assert foe.hp == left


def test_no_point_for_one_the_strike_killed(strike: Strike) -> None:
    _, hero, foe = harming(foes=[one("Foe", hp=1)])
    punch(strike, hero, foe, 12)
    assert foe.dead
    # None of the five.
    assert points(hero) == 5
