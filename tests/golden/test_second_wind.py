"""Second Wind (XPHB 91): "As a Bonus Action, you can use it to regain Hit Points equal
to 1d10 plus your Fighter level. You can use this feature twice. You regain one
expended use when you finish a Short Rest, and you regain all expended uses when you
finish a Long Rest. When you reach certain Fighter levels, you gain more uses of this
feature, as shown in the Second Wind column of the Fighter Features table."

The column is 2 up to level 3, 3 up to level 9 and 4 from level 10. The Fighter is level
5, with 60 hit points at most and 10 left, unless told otherwise.
"""

import pytest
from gate_fixtures import arm, hero_of, takes
from mastery_fixtures import seated

from dndsim.apl.apl import Apl, Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.second_wind import SecondWind
from dndsim.rules.enums import ActionCost, RecoveryTrigger

POOL = SecondWind.ID


def fight(level: int = 5, hp: int = 10) -> tuple[World, Creature, Apl]:
    hero = hero_of(level)
    hero.hp = hp
    world = seated([hero], [])
    policy = arm(hero, world, [Entry(POOL)], SecondWind)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, policy


@pytest.mark.parametrize(
    ("level", "uses"), [(1, 2), (3, 2), (4, 3), (9, 3), (10, 4), (12, 4)]
)
def test_the_uses_grow_with_the_level(level: int, uses: int) -> None:
    # The Second Wind column.
    _, hero, _ = fight(level)
    assert hero.resources[POOL].current == uses


@pytest.mark.parametrize(("level", "hp"), [(1, 18), (5, 22), (12, 29)])
def test_it_heals_a_d10_and_the_level(level: int, hp: int) -> None:
    world, hero, policy = fight(level)
    # 10 + 7 + 1 = 18, 10 + 7 + 5 = 22 and 10 + 7 + 12 = 29.
    assert takes(world, hero, policy, 7) == POOL
    assert hero.hp == hp


def test_it_costs_a_bonus_action_and_a_use() -> None:
    world, hero, policy = fight()
    takes(world, hero, policy, 7)
    # Of three uses two are left, and the Action.
    assert hero.resources[POOL].current == 2
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert hero.economy.can_spend(ActionCost.ACTION)
    # No second one with no Bonus Action.
    assert takes(world, hero, policy) is None


def test_no_more_than_the_hit_point_maximum() -> None:
    world, hero, policy = fight(hp=55)
    # 55 + 10 + 5 = 70 is over 60.
    takes(world, hero, policy, 10)
    assert hero.hp == 60


def test_the_uses_run_out_and_come_back_with_a_rest() -> None:
    world, hero, policy = fight()
    for _ in range(3):
        hero.economy.turn_started(hero.speed_ft)
        takes(world, hero, policy, 1)
    # 10 + 3 * (1 + 5) = 28, and a fourth is not to be had.
    assert (hero.hp, hero.resources[POOL].current) == (28, 0)
    hero.economy.turn_started(hero.speed_ft)
    assert takes(world, hero, policy) is None
    # A Short Rest regains one, and a Long Rest all three.
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert hero.resources[POOL].current == 1
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert hero.resources[POOL].current == 3
