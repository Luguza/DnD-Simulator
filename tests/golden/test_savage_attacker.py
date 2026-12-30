"""Savage Attacker (XPHB 201): "Once per turn when you hit a target with a weapon,
you can roll the weapon's damage dice twice and use either roll against the target."

The hero has Strength 16 and a greatsword: +6 against AC 15, so a 9 hits, for
2d6 + 3. The second roll of the dice comes last in a script.
"""

import pytest
from mastery_fixtures import FOES, HERO, at, fighter, seated

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.world import World
from dndsim.features.feats.savage_attacker import SavageAttacker
from golden_harness import Strike
from interaction_fixtures import Flaming
from weapon_fixtures import GREATSWORD


def fight() -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", GREATSWORD, seat=HERO, strength=16)
    foe = fighter("Foe", cell=1)
    hero.attach(SavageAttacker(hero))
    return seated([hero], [foe]), hero, foe


@pytest.mark.parametrize(
    "dice",
    [
        [3, 4, 6, 5],  # 7 and 11
        [6, 5, 3, 4],  # 11 and 7
        [6, 5, 6, 1],  # 11 and 7: a whole roll, not the better of each die
    ],
)
def test_the_better_of_two_rolls_is_used(strike: Strike, dice: list[int]) -> None:
    _, hero, foe = fight()
    # 11 + 3 = 14.
    assert strike(hero, foe, [9, *dice]).damage_dealt == 14


def test_a_critical_hit_rolls_all_its_dice_twice(strike: Strike) -> None:
    _, hero, foe = fight()
    # 4d6: 1 + 2 + 3 + 4 = 10 or 5 + 5 + 5 + 5 = 20; 20 + 3 = 23.
    struck = strike(hero, foe, [20, 1, 2, 3, 4, 5, 5, 5, 5])
    assert struck.damage_dealt == 23


def test_the_weapon_s_dice_alone(strike: Strike) -> None:
    _, hero, foe = fight()
    hero.attach(Flaming(hero))
    # 2d6 of 7, 1d6 Fire of 2, then 2d6 of 11: 11 + 3 + 2 = 16.
    assert strike(hero, foe, [9, 3, 4, 2, 6, 5]).damage_dealt == 16


def test_once_per_turn_on_anybodys_turn(strike: Strike) -> None:
    world, hero, foe = fight()
    # A miss (8 + 6 = 14) does not use it up.
    strike(hero, foe, [8])
    assert strike(hero, foe, [9, 3, 4, 6, 5]).damage_dealt == 14
    # 3 + 4 + 3 = 10.
    assert strike(hero, foe, [9, 3, 4]).damage_dealt == 10
    at(world, 1, FOES)
    # Another turn: 6 + 5 + 3 = 14 again.
    assert strike(hero, foe, [9, 3, 4, 6, 5]).damage_dealt == 14


def test_an_unarmed_strike_neither_gains_nor_uses_it(strike: Strike) -> None:
    _, hero, foe = fight()
    # 1 + 3 = 4.
    assert strike(hero, foe, [9], weapon=UNARMED_STRIKE).damage_dealt == 4
    # 6 + 5 + 3 = 14.
    assert strike(hero, foe, [9, 3, 4, 6, 5]).damage_dealt == 14
