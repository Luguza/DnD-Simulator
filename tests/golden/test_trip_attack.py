"""Trip Attack (XPHB 95): "When you hit a creature with an attack roll using a weapon
or an Unarmed Strike, you can expend one Superiority Die and add the die to the
attack's damage roll. If the target is Large or smaller, it must succeed on a Strength
saving throw or have the Prone condition."

The Battle Master is level 5: +6 with a longsword against AC 15, so an 8 misses and a
9 hits, for 1d8 + 3; four d8s; and a DC of 8 + 3 + 3 = 14, which the foe's d20 alone
is held to, on the world's script.
"""

import pytest
from battle_master_fixtures import dice, fight, one
from mastery_fixtures import HERO

from dndsim.core.timeline import Duration
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Condition, Outcome, Size
from golden_harness import Strike
from interaction_fixtures import WEAPON


@pytest.mark.parametrize("size", [Size.MEDIUM, Size.LARGE])
@pytest.mark.parametrize(("d20", "falls"), [(13, True), (14, False)])
def test_a_hit_has_the_die_and_a_strength_save_against_14(
    strike: Strike, d20: int, falls: bool, size: Size
) -> None:
    _, hero, foe = fight(TripAttack, rolls=[d20], foes=[one("Foe", size=size)])
    # 5 + 3 = 8 and 4: 60 - 12 = 48.
    struck = strike(hero, foe, [9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, TripAttack.ID: 4}
    assert foe.hp == 48
    assert foe.has_condition(Condition.PRONE) is falls
    # Four, less one.
    assert dice(hero) == 3


def test_the_save_is_strength(strike: Strike) -> None:
    strong = one("Foe", scores={Ability.STRENGTH: 16})
    _, hero, foe = fight(TripAttack, rolls=[11], foes=[strong])
    strike(hero, foe, [9, 5, 4])
    # 11 + 3 = 14 meets 14.
    assert not foe.has_condition(Condition.PRONE)


def test_a_huge_target_takes_the_die_and_makes_no_save(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, foes=[one("Foe", size=Size.HUGE)])
    # 5 + 3 + 4 = 12; no save is scripted, and one rolled would fail the test.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    assert not foe.has_condition(Condition.PRONE)
    assert dice(hero) == 3


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, rolls=[14])
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 5, 6, 4, 2])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 14, TripAttack.ID: 6}
    assert dice(hero) == 3


def test_with_an_unarmed_strike(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, rolls=[13])
    # 1 + 3 = 4 Bludgeoning, and 4.
    assert strike(hero, foe, [9, 4], weapon=UNARMED_STRIKE).damage_dealt == 8
    assert foe.has_condition(Condition.PRONE)


def test_a_miss_costs_nothing(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack)
    # 8 + 6 = 14 misses.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    assert dice(hero) == 4


def test_not_when_the_policy_declines(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, entries=[])
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert dice(hero) == 4


def test_a_target_the_damage_kills_makes_no_save(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, foes=[one("Foe", hp=12)])
    # 5 + 3 + 4 = 12, all it has.
    strike(hero, foe, [9, 5, 4])
    assert foe.dead
    assert not foe.has_condition(Condition.PRONE)


def test_four_hits_and_no_more(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, rolls=[20] * 4)
    # 1 + 3 + 1 = 5, four times, then 1 + 3 = 4.
    for _ in range(4):
        assert strike(hero, foe, [9, 1, 1]).damage_dealt == 5
    assert strike(hero, foe, [9, 1]).damage_dealt == 4
    assert dice(hero) == 0


def test_the_profile() -> None:
    _, hero, _ = fight(TripAttack)
    assert TripAttack.DEBUFF_PROFILE is not None
    # 8 + 3 + 3 = 14.
    assert TripAttack.DEBUFF_PROFILE.of(TripAttack(hero)) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
        save=Save(Ability.STRENGTH, 14),
    )
