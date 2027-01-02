"""Precision Attack (XPHB 95): "When you miss with an attack roll, you can expend one
Superiority Die, roll that die, and add it to the attack roll, potentially causing the
attack to hit."

The Battle Master is level 5: +6 with a longsword against AC 15, so an 8 misses by 1,
for 1d8 + 3; and four d8s. The die is on the attack's script, after the d20.
"""

import pytest
from battle_master_fixtures import battle_master, dice, fight

from dndsim.apl.apl import Entry
from dndsim.core.dice import Dice
from dndsim.creatures.stats import Weapon
from dndsim.features.classes.fighter.battle_master.precision_attack import (
    PrecisionAttack,
)
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import Condition, Outcome
from golden_harness import Strike
from interaction_fixtures import WEAPON
from weapon_fixtures import LONGSWORD


@pytest.mark.parametrize(
    ("d20", "die", "hits"),
    # 5 + 6 = 11: 4 more make 15, 3 do not. 2 + 6 = 8 is 7 short.
    [(5, 4, True), (5, 3, False), (2, 7, True), (8, 1, True)],
)
def test_a_miss_has_the_die(strike: Strike, d20: int, die: int, hits: bool) -> None:
    _, hero, foe = fight(PrecisionAttack)
    struck = strike(hero, foe, [d20, die, 5] if hits else [d20, die])
    # The die is on the attack roll alone: 5 + 3 = 8.
    assert struck.damage_dealt == (8 if hits else 0)
    assert dice(hero) == 3


def test_a_hit_costs_nothing(strike: Strike) -> None:
    _, hero, foe = fight(PrecisionAttack)
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert dice(hero) == 4


def test_a_natural_1_misses_whatever_is_added(strike: Strike) -> None:
    _, hero, foe = fight(PrecisionAttack)
    # 1 + 6 = 7, 8 short.
    assert strike(hero, foe, [1]).outcome is Outcome.CRITICAL_MISS
    assert dice(hero) == 4


def test_not_when_no_face_makes_it_up(strike: Strike) -> None:
    # Dexterity 10 and proficiency +3: 3 + 3 = 6 is 9 short, and 4 + 3 = 7 is 8.
    bow = Weapon(
        name="Bow", damage=Dice(1, 6), damage_type=LONGSWORD.damage_type, reach_ft=5
    )
    weak = battle_master(strength=10, weapon=bow)
    _, hero, foe = fight(PrecisionAttack, hero=weak)
    assert strike(hero, foe, [3]).outcome is Outcome.MISS
    assert dice(hero) == 4
    # 1d6, with no modifier.
    assert strike(hero, foe, [4, 8, 5]).damage_dealt == 5
    assert dice(hero) == 3


def test_a_d10_makes_up_more(strike: Strike) -> None:
    # Level 10: proficiency +4, and Strength 10. 2 + 4 = 6 is 9 short.
    weak = battle_master(level=10, strength=10)
    _, hero, foe = fight(PrecisionAttack, hero=weak)
    # 1d8, with no modifier.
    assert strike(hero, foe, [2, 9, 5]).damage_dealt == 5
    # Five at that level, less one.
    assert dice(hero) == 4


def test_the_policy_says_how_short(strike: Strike) -> None:
    entry = Entry(PrecisionAttack.ID, with_=(("short", "3"),))
    _, hero, foe = fight(PrecisionAttack, entries=[entry])
    # 11 is 4 short of 15, and 12 is 3.
    strike(hero, foe, [5])
    assert dice(hero) == 4
    assert strike(hero, foe, [6, 3, 5]).damage_dealt == 8
    assert dice(hero) == 3


def test_the_hit_has_had_its_maneuver(strike: Strike) -> None:
    # "You can use only one maneuver per attack" (XPHB 93).
    _, hero, foe = fight(PrecisionAttack, TripAttack)
    # 5 + 3 = 8, with no die, and no save is scripted.
    struck = strike(hero, foe, [8, 1, 5])
    assert struck.parts_by_source == {WEAPON: 8}
    assert not foe.has_condition(Condition.PRONE)
    assert dice(hero) == 3


def test_not_when_the_policy_declines(strike: Strike) -> None:
    _, hero, foe = fight(PrecisionAttack, entries=[])
    # 8 + 6 = 14 misses.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    assert dice(hero) == 4


def test_the_profile() -> None:
    _, hero, _ = fight(PrecisionAttack)
    assert PrecisionAttack.BUFF_PROFILE is not None
    # A d8 at level 5.
    assert PrecisionAttack.BUFF_PROFILE.of(PrecisionAttack(hero)) == Perturbation(
        to_hit=Amount("1d8")
    )
