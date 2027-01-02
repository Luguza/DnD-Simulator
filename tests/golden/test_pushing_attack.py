"""Pushing Attack (XPHB 95): "Add the Superiority Die to the attack's damage roll. If
the target is Large or smaller, it must succeed on a Strength saving throw or be pushed
up to 15 feet directly away from you."

The Battle Master is level 5: +6 with a longsword against AC 15, so a 9 hits, for
1d8 + 3; four d8s; and a DC of 8 + 3 + 3 = 14, which the foe's d20 alone is held to,
on the world's script. The foe starts 5 feet away.
"""

import pytest
from battle_master_fixtures import dice, fight, one

from dndsim.apl.apl import Entry
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.fighter.battle_master.pushing_attack import PushingAttack
from dndsim.rules.enums import Size
from golden_harness import Strike
from interaction_fixtures import WEAPON


@pytest.mark.parametrize("size", [Size.MEDIUM, Size.LARGE])
@pytest.mark.parametrize(
    ("d20", "distance"),
    # 5 + 15 = 20 feet.
    [(13, 20), (14, 5)],
)
def test_a_hit_has_the_die_and_a_strength_save_against_14(
    strike: Strike, d20: int, distance: int, size: Size
) -> None:
    _, hero, foe = fight(PushingAttack, rolls=[d20], foes=[one("Foe", size=size)])
    # 5 + 3 = 8, and 4.
    struck = strike(hero, foe, [9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, PushingAttack.ID: 4}
    assert hero.distance_to(foe) == distance
    assert dice(hero) == 3


def test_a_huge_target_takes_the_die_and_makes_no_save(strike: Strike) -> None:
    _, hero, foe = fight(PushingAttack, foes=[one("Foe", size=Size.HUGE)])
    # 5 + 3 + 4 = 12; no save is scripted, and one rolled would fail the test.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    assert hero.distance_to(foe) == 5
    assert dice(hero) == 3


@pytest.mark.parametrize(
    ("feet", "distance"),
    # "Up to 15 feet": 5 + 5, 5 + 0, and no more than 5 + 15.
    [("5", 10), ("0", 5), ("30", 20)],
)
def test_the_policy_says_how_far(strike: Strike, feet: str, distance: int) -> None:
    entry = Entry(PushingAttack.ID, with_=(("feet", feet),))
    _, hero, foe = fight(PushingAttack, rolls=[13], entries=[entry])
    strike(hero, foe, [9, 5, 4])
    assert hero.distance_to(foe) == distance


def test_with_an_unarmed_strike(strike: Strike) -> None:
    _, hero, foe = fight(PushingAttack, rolls=[13])
    # 1 + 3 = 4 Bludgeoning, and 4.
    assert strike(hero, foe, [9, 4], weapon=UNARMED_STRIKE).damage_dealt == 8
    # 5 + 15.
    assert hero.distance_to(foe) == 20


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    _, hero, foe = fight(PushingAttack, rolls=[14])
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 5, 6, 4, 2])
    assert struck.parts_by_source == {WEAPON: 14, PushingAttack.ID: 6}


def test_not_when_the_policy_declines(strike: Strike) -> None:
    _, hero, foe = fight(PushingAttack, entries=[])
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert dice(hero) == 4
