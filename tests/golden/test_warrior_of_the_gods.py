"""Warrior of the Gods (XPHB 57): "You have a pool of four d12s that you can spend to
heal yourself. As a Bonus Action, you can expend dice from the pool, roll them, and
regain a number of Hit Points equal to the roll's total. Your pool regains all
expended dice when you finish a Long Rest. The pool's maximum number of dice increases
by one when you reach Barbarian levels 6 (5 dice), 12 (6 dice), and 17 (7 dice)."

The Barbarian is level 5, with 60 hit points at most and 10 left.
"""

import pytest

from dndsim.apl.apl import Apl, Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.zealot.warrior_of_the_gods import (
    WarriorOfTheGods,
)
from dndsim.rules.enums import ActionCost, RecoveryTrigger
from interaction_fixtures import creature

POOL = WarriorOfTheGods.ID


def zealot(*, level: int = 5, hp: int = 10) -> tuple[World, Creature]:
    hero = creature("Hero", level=level)
    hero.attach(WarriorOfTheGods(hero))
    hero.hp = hp
    world = World()
    world.seat(hero, "heroes")
    return world, hero


def heals(world: World, hero: Creature, *faces: int, dice: str | None = None) -> bool:
    """A new turn whose policy expends `dice` of the pool, if it can."""
    hero.economy.turn_started(hero.speed_ft)
    with_ = () if dice is None else (("dice", dice),)
    policy = Apl(
        [Entry(POOL, with_=with_)],
        actions=[POOL],
        params={POOL: WarriorOfTheGods.PARAMS},
    ).bind(hero, world)
    command = policy.choose(hero, offers(world, hero))
    if command is None:
        return False
    rng = ScriptedRng(faces)
    command.execute(rng=rng)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert hero.economy.actions == 1
    return True


@pytest.mark.parametrize(
    ("level", "dice"),
    [(3, 4), (5, 4), (6, 5), (11, 5), (12, 6), (16, 6), (17, 7), (20, 7)],
)
def test_the_pool_grows_with_the_level(level: int, dice: int) -> None:
    # Four, and one more at each of 6, 12 and 17.
    _, hero = zealot(level=level)
    assert hero.resources[POOL].current == dice


def test_the_dice_expended_are_the_hit_points_regained() -> None:
    world, hero = zealot()
    assert heals(world, hero, 7)
    # One die, unless the policy says more: 10 + 7 = 17.
    assert (hero.hp, hero.resources[POOL].current) == (17, 3)
    assert heals(world, hero, 1, 12, dice="2")
    # 17 + 1 + 12 = 30.
    assert (hero.hp, hero.resources[POOL].current) == (30, 1)


def test_no_more_dice_than_are_left() -> None:
    world, hero = zealot()
    assert heals(world, hero, 1, 2, 3, 4, dice="9")
    # All four: 10 + 1 + 2 + 3 + 4 = 20.
    assert (hero.hp, hero.resources[POOL].current) == (20, 0)
    assert not heals(world, hero)
    # A Short Rest regains none, and a Long Rest all four.
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert hero.resources[POOL].current == 0
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert hero.resources[POOL].current == 4


def test_no_more_than_the_hit_point_maximum() -> None:
    world, hero = zealot(hp=55)
    # 55 + 12 = 67 is over 60, and the die is spent.
    assert heals(world, hero, 12)
    assert (hero.hp, hero.resources[POOL].current) == (60, 3)
