"""Evasive Footwork (XPHB 95): "As a Bonus Action, you can expend one Superiority Die
and take the Disengage action. You also roll the die and add the number rolled to your
AC until the start of your next turn."

The Battle Master has AC 15 and four d8s; the foe a longsword at +3 for 1d8, so a 12
hits AC 15.
"""

from battle_master_fixtures import battle_master, dice, fight, one, take
from mastery_fixtures import HERO, at

from dndsim.actions.disengage import disengaged
from dndsim.core.dice import Dice
from dndsim.core.timeline import Duration, TurnPhase
from dndsim.features.classes.fighter.battle_master.evasive_footwork import (
    EvasiveFootwork,
)
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import ActionCost, Outcome
from golden_harness import Strike
from weapon_fixtures import LONGSWORD


def test_the_number_rolled_is_on_the_ac_until_the_next_turn(strike: Strike) -> None:
    world, hero, foe = fight(EvasiveFootwork, foes=[one("Foe", weapon=LONGSWORD)])
    assert take(world, hero, EvasiveFootwork, rolls=[5])
    # Four, less one, and one roll: 15 + 5 = 20.
    assert dice(hero) == 3
    # 16 + 3 = 19 misses, 17 + 3 = 20 hits, and so again after the turn's end.
    assert strike(foe, hero, [16]).outcome is Outcome.MISS
    at(world, 1, HERO, TurnPhase.END)
    assert strike(foe, hero, [16]).outcome is Outcome.MISS
    assert strike(foe, hero, [17, 4]).outcome is Outcome.HIT
    at(world, 2, HERO)
    # 12 + 3 = 15 hits the 15 it is again.
    assert strike(foe, hero, [12, 4]).outcome is Outcome.HIT


def test_a_bonus_action_that_is_the_disengage_action() -> None:
    world, hero, _ = fight(EvasiveFootwork)
    assert take(world, hero, EvasiveFootwork, rolls=[1])
    assert disengaged(hero)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    # One Bonus Action a turn, though three dice are left.
    assert not take(world, hero, EvasiveFootwork)
    assert dice(hero) == 3
    at(world, 1, HERO, TurnPhase.END)
    assert not disengaged(hero)


def test_four_times_and_no_more() -> None:
    # Four dice at level 5, one each time.
    world, hero, _ = fight(EvasiveFootwork)
    for left in (3, 2, 1, 0):
        assert take(world, hero, EvasiveFootwork, rolls=[1])
        assert dice(hero) == left
        hero.economy.turn_started(30)
    assert not take(world, hero, EvasiveFootwork)


def test_a_d10_from_level_10(strike: Strike) -> None:
    swordsman = one("Foe", weapon=LONGSWORD)
    hero = battle_master(level=10)
    world, hero, foe = fight(EvasiveFootwork, hero=hero, foes=[swordsman])
    # 15 + 9 = 24, and 19 + 3 = 22 misses.
    assert take(world, hero, EvasiveFootwork, rolls=[9])
    assert strike(foe, hero, [19]).outcome is Outcome.MISS


def test_the_profile() -> None:
    # Level 5's d8.
    _, hero, _ = fight(EvasiveFootwork)
    assert EvasiveFootwork.BUFF_PROFILE is not None
    assert EvasiveFootwork.BUFF_PROFILE.of(EvasiveFootwork(hero)) == Perturbation(
        target_ac=Amount(Dice(1, 8)),
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
