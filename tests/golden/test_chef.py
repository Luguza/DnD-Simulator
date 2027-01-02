"""Chef (XPHB 202): "Bolstering Treats. With 1 hour of work or when you finish a Long
Rest, you can cook a number of treats equal to your Proficiency Bonus [...]. A creature
can use a Bonus Action to eat one of those treats to gain a number of Temporary Hit
Points equal to your Proficiency Bonus."

The Proficiency Bonus is +3 at level 5 and +4 at level 9. A fight starts as after a Long
Rest.
"""

import pytest
from gate_fixtures import arm, hero_of, takes
from mastery_fixtures import seated

from dndsim.apl.apl import Apl, Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.feats.chef import Chef
from dndsim.rules.enums import ActionCost, RecoveryTrigger
from interaction_fixtures import dummy


def fight(level: int = 5) -> tuple[World, Creature, Apl]:
    hero = hero_of(level)
    world = seated([hero], [dummy()])
    policy = arm(hero, world, [Entry(Chef.ID, move="hold")], Chef)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, policy


def treats(hero: Creature) -> int:
    return hero.resources[Chef.ID].current


def eats(world: World, hero: Creature, policy: Apl) -> bool:
    """Whether it can, on a turn of its own."""
    hero.economy.turn_started(hero.speed_ft)
    return takes(world, hero, policy) is not None


@pytest.mark.parametrize(("level", "bonus", "left"), [(5, 3, 2), (9, 4, 3)])
def test_a_treat_for_the_bonus_action(level: int, bonus: int, left: int) -> None:
    world, hero, policy = fight(level)
    assert takes(world, hero, policy) == Chef.ID
    # The Proficiency Bonus, and one treat less than it.
    assert (hero.temp_hp, treats(hero)) == (bonus, left)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_as_many_treats_as_the_bonus_until_a_long_rest() -> None:
    world, hero, policy = fight()
    for _ in range(3):
        assert eats(world, hero, policy)
        hero.temp_hp = 0
    assert not eats(world, hero, policy)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert treats(hero) == 0
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    # All three.
    assert treats(hero) == 3


def test_none_is_eaten_for_nothing() -> None:
    world, hero, policy = fight()
    hero.temp_hp = 3
    assert not eats(world, hero, policy)
    hero.temp_hp = 2
    assert eats(world, hero, policy)
    # 3 in the place of 2, and not 2 + 3; 3 - 1 treats left.
    assert (hero.temp_hp, treats(hero)) == (3, 2)
