"""Rally (XPHB 95): "As a Bonus Action, you can expend one Superiority Die to bolster
the resolve of a companion. Choose an ally of yours within 30 feet of yourself who can
see or hear you. That creature gains Temporary Hit Points equal to the Superiority Die
roll plus half your Fighter level (round down)."

The Battle Master is level 5 with four d8s: half its level is 2.
"""

import pytest
from battle_master_fixtures import battle_master, dice, fight, one, take
from mastery_fixtures import LATER

from dndsim.conditions.blinded import Blinded
from dndsim.conditions.deafened import Deafened
from dndsim.conditions.unconscious import Unconscious
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.rally import Rally
from dndsim.rules.enums import ActionCost


def rallying(*cells: int, level: int = 5) -> tuple[World, Creature, list[Creature]]:
    """The Battle Master, and an ally at each of `cells`."""
    allies = [one(f"Ally {cell}", cell=cell, seat=LATER) for cell in cells]
    hero = battle_master(level=level)
    world, hero, _ = fight(Rally, hero=hero, allies=allies)
    return world, hero, allies


@pytest.mark.parametrize(
    ("level", "rolled", "gained"),
    # 6 + 2; 6 + 7 // 2 = 6 + 3; and a d10 at level 10: 9 + 5.
    [(5, 6, 8), (7, 6, 9), (10, 9, 14)],
)
def test_the_die_and_half_the_level(level: int, rolled: int, gained: int) -> None:
    world, hero, (ally,) = rallying(6, level=level)
    before = dice(hero)
    # 6 squares off, 30 feet.
    assert take(world, hero, Rally, rolls=[rolled])
    assert ally.temp_hp == gained
    assert hero.temp_hp == 0
    assert dice(hero) == before - 1
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_not_farther_than_30_feet_nor_for_oneself() -> None:
    world, hero, _ = rallying(7)
    # 35 feet, and nobody else.
    assert not take(world, hero, Rally)
    assert dice(hero) == 4


def test_the_first_the_policy_names_that_is_near_enough() -> None:
    world, hero, (far, near, nearer) = rallying(7, 3, 2)
    assert take(world, hero, Rally, rolls=[4])
    # 4 + 2 = 6.
    assert [far.temp_hp, near.temp_hp, nearer.temp_hp] == [0, 6, 0]


def test_the_die_is_kept_when_whom_the_policy_names_is_too_far() -> None:
    # The one named is 35 feet away: all four dice are left.
    world, hero, (far, near) = rallying(7, 3)
    assert take(world, hero, Rally, creature="farthest of allies")
    assert (far.temp_hp, near.temp_hp) == (0, 0)
    assert dice(hero) == 4


def test_an_ally_that_neither_sees_nor_hears_it() -> None:
    world, hero, (ally,) = rallying(1)
    ally.effects.apply(Blinded(ally))
    # It hears: 1 + 2 = 3.
    assert take(world, hero, Rally, rolls=[1])
    assert ally.temp_hp == 3
    hero.economy.turn_started(30)
    ally.effects.apply(Deafened(ally))
    assert not take(world, hero, Rally)


def test_an_unconscious_ally_is_aware_of_nothing() -> None:
    world, hero, (ally,) = rallying(1)
    ally.effects.apply(Unconscious(ally))
    assert not take(world, hero, Rally)


def test_temporary_hit_points_do_not_add_up() -> None:
    world, hero, (ally,) = rallying(1)
    assert take(world, hero, Rally, rolls=[8])
    hero.economy.turn_started(30)
    # 8 + 2 = 10, which 1 + 2 = 3 does not replace.
    assert take(world, hero, Rally, rolls=[1])
    assert ally.temp_hp == 10
    assert dice(hero) == 2
