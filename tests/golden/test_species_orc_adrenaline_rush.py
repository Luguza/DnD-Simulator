"""Adrenaline Rush (XPHB 195): "You can take the Dash action as a Bonus Action. When you
do so, you gain a number of Temporary Hit Points equal to your Proficiency Bonus. You
can use this trait a number of times equal to your Proficiency Bonus, and you regain all
expended uses when you finish a Short or Long Rest."

The Orc has a Speed of 30 feet. Its Proficiency Bonus is +3 at level 5 and +4 at 9.
"""

import pytest
from gate_fixtures import arm, hero_of, takes
from mastery_fixtures import seated

from dndsim.apl.apl import Apl, Entry
from dndsim.conditions.grappled import Grappled
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.species.orc.adrenaline_rush import AdrenalineRush
from dndsim.rules.enums import ActionCost, RecoveryTrigger
from interaction_fixtures import dummy


def fight(level: int = 5) -> tuple[World, Creature, Creature, Apl]:
    hero, foe = hero_of(level), dummy()
    world = seated([hero], [foe])
    policy = arm(hero, world, [Entry(AdrenalineRush.ID, move="hold")], AdrenalineRush)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe, policy


def uses(hero: Creature) -> int:
    return hero.resources[AdrenalineRush.ID].current


def rush(world: World, hero: Creature, policy: Apl) -> bool:
    """Whether it can, on a turn of its own."""
    hero.economy.turn_started(hero.speed_ft)
    return takes(world, hero, policy) is not None


@pytest.mark.parametrize(("level", "bonus", "left"), [(5, 3, 2), (9, 4, 3)])
def test_a_dash_and_temporary_hit_points_for_the_bonus_action(
    level: int, bonus: int, left: int
) -> None:
    world, hero, _, policy = fight(level)
    assert takes(world, hero, policy) == AdrenalineRush.ID
    # 30 + 30 feet, the Proficiency Bonus, and one use less than it.
    assert (hero.economy.movement_ft, hero.temp_hp, uses(hero)) == (60, bonus, left)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_they_do_not_add_up() -> None:
    world, hero, _, policy = fight()
    rush(world, hero, policy)
    rush(world, hero, policy)
    # 3, and not 3 + 3.
    assert hero.temp_hp == 3
    hero.temp_hp = 5
    # The better 5 are kept.
    rush(world, hero, policy)
    assert hero.temp_hp == 5


@pytest.mark.parametrize(
    "rest", [RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST]
)
def test_three_times_until_a_rest(rest: RecoveryTrigger) -> None:
    world, hero, _, policy = fight()
    for _ in range(3):
        assert rush(world, hero, policy)
    assert not rush(world, hero, policy)
    hero.resources.recover(rest)
    # All three.
    assert uses(hero) == 3


def test_at_speed_0_only_the_temporary_hit_points() -> None:
    world, hero, foe, policy = fight()
    hero.effects.apply(Grappled(hero, caster=foe))
    assert rush(world, hero, policy)
    # No movement, and the 3.
    assert (hero.economy.movement_ft, hero.temp_hp) == (0, 3)
