"""Feinting Attack (XPHB 95, 93): "As a Bonus Action, you can expend one Superiority Die
to feint, choosing one creature within 5 feet of yourself as your target. You have
Advantage on your next attack roll against that target this turn. If that attack hits,
add the Superiority Die to the attack's damage roll. [...] You can use only one maneuver
per attack."

The Battle Master is level 5: a longsword at +6 against AC 15 for 1d8 + 3, so an 8
misses and a 9 hits, and four d8s.
"""

from battle_master_fixtures import dice, fight, one, take
from mastery_fixtures import HERO, at

from dndsim.core.dice import Dice
from dndsim.core.timeline import Duration, TurnPhase
from dndsim.features.classes.fighter.battle_master.aimed_die import AimedDie
from dndsim.features.classes.fighter.battle_master.feinting_attack import FeintingAttack
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import ActionCost, Condition, Outcome
from golden_harness import Strike
from interaction_fixtures import WEAPON


def test_advantage_and_the_die_on_one_attack(strike: Strike) -> None:
    world, hero, foe = fight(FeintingAttack)
    assert take(world, hero, FeintingAttack)
    assert dice(hero) == 3
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    # The better of 2 and 9 hits: 5 + 3 = 8, and 4.
    struck = strike(hero, foe, [2, 9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, AimedDie.ID: 4}
    # The next has one d20 and no die: 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).parts_by_source == {WEAPON: 8}
    assert dice(hero) == 3


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    world, hero, foe = fight(FeintingAttack)
    take(world, hero, FeintingAttack)
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 3, 5, 6, 4, 2])
    assert struck.parts_by_source == {WEAPON: 14, AimedDie.ID: 6}


def test_a_miss_uses_it_up(strike: Strike) -> None:
    world, hero, foe = fight(FeintingAttack)
    take(world, hero, FeintingAttack)
    assert strike(hero, foe, [2, 8]).outcome is Outcome.MISS
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8


def test_an_attack_against_another_leaves_it(strike: Strike) -> None:
    other = one("Other", cell=-1)
    world, hero, foe = fight(FeintingAttack, foes=[one("Foe"), other])
    take(world, hero, FeintingAttack, creature="first of enemies")
    # 5 + 3 = 8 on one d20; then 5 + 3 + 4 = 12 on two.
    assert strike(hero, other, [9, 5]).damage_dealt == 8
    assert strike(hero, foe, [2, 9, 5, 4]).damage_dealt == 12


def test_no_other_maneuver_on_that_attack(strike: Strike) -> None:
    world, hero, foe = fight(TripAttack, FeintingAttack, rolls=[20])
    take(world, hero, FeintingAttack)
    # 5 + 3 + 4 = 12, with no second die expended and no save.
    assert strike(hero, foe, [2, 9, 5, 4]).damage_dealt == 12
    assert dice(hero) == 3
    assert not foe.has_condition(Condition.PRONE)
    # The next may have one: 12 again, with Trip Attack's.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    assert dice(hero) == 2


def test_only_this_turn(strike: Strike) -> None:
    world, hero, foe = fight(FeintingAttack)
    take(world, hero, FeintingAttack)
    at(world, 1, HERO, TurnPhase.END)
    # 5 + 3 = 8 on one d20.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8


def test_nobody_within_5_feet() -> None:
    # The foe is 10 feet away: all four dice are left.
    world, hero, _ = fight(FeintingAttack, foes=[one("Foe", cell=2)])
    assert not take(world, hero, FeintingAttack)
    assert dice(hero) == 4


def test_the_die_is_kept_when_whom_the_policy_names_is_too_far() -> None:
    # The one named is 15 feet away: all four dice are left.
    foes = [one("Foe"), one("Far", cell=3)]
    world, hero, _ = fight(FeintingAttack, foes=foes)
    assert take(world, hero, FeintingAttack, creature="farthest of enemies")
    assert dice(hero) == 4


def test_the_profile() -> None:
    # Level 5's d8.
    _, hero, _ = fight(FeintingAttack)
    assert FeintingAttack.BUFF_PROFILE is not None
    assert FeintingAttack.BUFF_PROFILE.of(FeintingAttack(hero)) == Perturbation(
        advantage=True,
        damage_per_hit=Amount(Dice(1, 8)),
        duration=Duration.until_end_of_current_turn(),
    )
