"""Tavern Brawler (XPHB 202): "you can deal Bludgeoning damage equal to 1d4 plus your
Strength modifier instead of the normal damage of an Unarmed Strike", "you can reroll
the die if it rolls a 1, and you must use the new roll", and "When you hit a creature
with an Unarmed Strike as part of the Attack action on your turn, you can deal damage
to the target and also push it 5 feet away from you. You can use this benefit only
once per turn."

The hero has Strength 16: +6 against AC 15, so an 8 misses and a 9 hits. The normal
damage of its Unarmed Strike is 1 + 3. The foe stands 5 feet away.
"""

import pytest
from mastery_fixtures import FOES, HERO, at, fighter, give, seated

from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.world import World
from dndsim.features.feats.tavern_brawler import TavernBrawler
from dndsim.rules.enums import Ability, Size
from golden_harness import Strike
from weapon_fixtures import LONGSWORD


def fight(
    *, declines: bool = False, dexterity: int = 10, size: Size = Size.MEDIUM
) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", LONGSWORD, seat=HERO, strength=16, dexterity=dexterity)
    foe = fighter("Foe", cell=1, size=size)
    world = seated([hero], [foe])
    give(hero, world, TavernBrawler, declines=declines)
    return world, hero, foe


@pytest.mark.parametrize(
    ("faces", "dealt"),
    [
        ([9, 3], 6),  # 3 + 3
        ([9, 1, 4], 7),  # the 1 rolled again: 4 + 3
        ([9, 1, 1], 4),  # the new roll counts, a 1 too: 1 + 3
        ([20, 2, 3], 8),  # 2d4, 2 + 3, + 3
        ([20, 2, 1, 4], 9),  # 2d4, 2 and a 1 rolled again, 4, + 3
    ],
)
def test_an_unarmed_strike_deals_1d4_and_rerolls_a_1(
    strike: Strike, faces: list[int], dealt: int
) -> None:
    _, hero, foe = fight()
    assert strike(hero, foe, faces, weapon=UNARMED_STRIKE).damage_dealt == dealt


def test_it_adds_the_strength_modifier_whatever_the_strike_was_made_with(
    strike: Strike,
) -> None:
    # A strike made with Dexterity 18 (+4): 9 + 7 hits, for 1 + 4 = 5 or
    # 1d4 + 3, which is more on the average. 4 + 3 = 7.
    _, hero, foe = fight(dexterity=18)
    struck = strike(hero, foe, [9, 4], weapon=UNARMED_STRIKE, ability=Ability.DEXTERITY)
    assert struck.damage_dealt == 7


def test_a_weapon_gains_nothing(strike: Strike) -> None:
    _, hero, foe = fight()
    # 1d8 of 1, not rolled again, + 3 = 4.
    assert strike(hero, foe, [9, 1], attack_action=True).damage_dealt == 4
    assert hero.distance_to(foe) == 5


@pytest.mark.parametrize("size", [Size.MEDIUM, Size.HUGE])
def test_an_attack_action_s_hit_pushes_once_per_turn(
    strike: Strike, size: Size
) -> None:
    _, hero, foe = fight(size=size)
    # A miss, 8 + 6 = 14, pushes nobody and uses nothing up.
    strike(hero, foe, [8], weapon=UNARMED_STRIKE, attack_action=True)
    assert hero.distance_to(foe) == 5
    # The hit deals 3 + 3 = 6 too, and 5 feet more make 10.
    struck = strike(hero, foe, [9, 3], weapon=UNARMED_STRIKE, attack_action=True)
    assert struck.damage_dealt == 6
    assert hero.distance_to(foe) == 10
    hero.position = Cell(1, 0)
    strike(hero, foe, [9, 3], weapon=UNARMED_STRIKE, attack_action=True)
    assert hero.distance_to(foe) == 5


def test_no_push_outside_the_attack_action_off_turn_or_not_wanted(
    strike: Strike,
) -> None:
    # Each hit deals 3 + 3 = 6, and leaves the foe 5 feet away.
    _, hero, foe = fight()
    struck = strike(hero, foe, [9, 3], weapon=UNARMED_STRIKE)
    assert (struck.damage_dealt, hero.distance_to(foe)) == (6, 5)
    world, hero, foe = fight()
    at(world, 1, FOES)
    struck = strike(hero, foe, [9, 3], weapon=UNARMED_STRIKE, attack_action=True)
    assert (struck.damage_dealt, hero.distance_to(foe)) == (6, 5)
    _, hero, foe = fight(declines=True)
    struck = strike(hero, foe, [9, 3], weapon=UNARMED_STRIKE, attack_action=True)
    assert (struck.damage_dealt, hero.distance_to(foe)) == (6, 5)
