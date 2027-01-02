"""Durable (XPHB 203): "Defy Death. You have Advantage on Death Saving Throws. Speedy
Recovery. As a Bonus Action, you can expend one of your Hit Point Dice, roll the die,
and regain a number of Hit Points equal to the roll."

The hero is level 5, with five d10s, 60 hit points at most and Constitution 10.
"""

import pytest
from gate_fixtures import arm, hero_of, takes
from mastery_fixtures import seated

from dndsim.apl.apl import Apl, Entry
from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import HIT_POINT_DICE, hit_point_dice
from dndsim.engine.dying import death_save
from dndsim.engine.world import World
from dndsim.features.feats.durable import Durable
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory
from interaction_fixtures import dummy


def fight(hp: int) -> tuple[World, Creature, Apl]:
    """The hero's turn, with so many hit points."""
    hero = hero_of(5)
    hero.resources.add(hit_point_dice(Dice(1, 10)))
    world = seated([hero], [dummy()])
    policy = arm(hero, world, [Entry(Durable.ID, move="hold")], Durable)
    hero.economy.turn_started(hero.speed_ft)
    hero.hp = hp
    return world, hero, policy


def dice(hero: Creature) -> int:
    return hero.resources[HIT_POINT_DICE].current


def test_death_saving_throws_have_advantage(scripted_rng: ScriptedRngFactory) -> None:
    _, hero, _ = fight(0)
    # The 12 of 3 and 12 is a success, and the 3 no failure.
    result = death_save(hero, rng=scripted_rng([3, 12]))
    assert (result.successes, result.failures) == (1, 0)


def test_a_die_for_the_bonus_action() -> None:
    world, hero, policy = fight(40)
    assert takes(world, hero, policy, 7) == Durable.ID
    # 40 + 7, and 5 - 1 dice left.
    assert (hero.hp, dice(hero)) == (47, 4)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_no_more_than_the_maximum() -> None:
    world, hero, policy = fight(57)
    takes(world, hero, policy, 7)
    # 57 + 7 is over 60.
    assert hero.hp == 60


@pytest.mark.parametrize("hp", [60, 0])
def test_nothing_to_regain_or_nobody_to_act(hp: int) -> None:
    world, hero, policy = fight(hp)
    assert takes(world, hero, policy) is None
    # All five.
    assert dice(hero) == 5


def test_none_once_the_dice_are_gone() -> None:
    world, hero, policy = fight(10)
    for _ in range(5):
        hero.economy.turn_started(hero.speed_ft)
        assert takes(world, hero, policy, 1) == Durable.ID
    hero.economy.turn_started(hero.speed_ft)
    assert takes(world, hero, policy) is None
    # 10 + 5 * 1.
    assert (hero.hp, dice(hero)) == (15, 0)
