"""Great Weapon Fighting (XPHB 209): "When you roll damage for an attack you make
with a Melee weapon that you are holding with two hands, you can treat any 1 or 2 on
a damage die as a 3. The weapon must have the Two-Handed or Versatile property to
gain this benefit."

The hero has Strength 16 and Dexterity 16: +6 against AC 15, so a 9 hits, for the
weapon's dice + 3.
"""

from dataclasses import replace

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.great_weapon_fighting import GreatWeaponFighting
from golden_harness import Strike
from interaction_fixtures import Flaming
from weapon_fixtures import GREATSWORD, LONGBOW, LONGSWORD


def fight(weapon: Weapon, *, apart: int = 1) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", weapon, seat=HERO, strength=16, dexterity=16)
    foe = fighter("Foe", cell=apart)
    hero.attach(GreatWeaponFighting(hero))
    return seated([hero], [foe]), hero, foe


@pytest.mark.parametrize(
    ("dice", "dealt"),
    [
        ([1, 2], 9),  # 3 + 3, + 3
        ([2, 4], 10),  # 3 + 4, + 3
        ([3, 6], 12),  # 3 + 6, + 3: a 3 is a 3 already
    ],
)
def test_a_1_or_a_2_counts_as_a_3(strike: Strike, dice: list[int], dealt: int) -> None:
    _, hero, foe = fight(GREATSWORD)
    assert strike(hero, foe, [9, *dice]).damage_dealt == dealt


def test_the_dice_of_a_critical_hit_too(strike: Strike) -> None:
    _, hero, foe = fight(GREATSWORD)
    # 4d6 of 1, 2, 1, 5: 3 + 3 + 3 + 5, + 3 = 17.
    assert strike(hero, foe, [20, 1, 2, 1, 5]).damage_dealt == 17


def test_a_damage_die_another_feature_adds_too(strike: Strike) -> None:
    _, hero, foe = fight(GREATSWORD)
    hero.attach(Flaming(hero))
    # 4 + 4 + 3 = 11, and 1d6 Fire of 1 counts as 3: 14.
    assert strike(hero, foe, [9, 4, 4, 1]).damage_dealt == 14


def test_a_versatile_weapon_in_two_hands_and_not_in_one(strike: Strike) -> None:
    _, hero, foe = fight(replace(LONGSWORD, damage=Dice(1, 10)))
    # 1d10 of 1 counts as 3, + 3 = 6.
    assert strike(hero, foe, [9, 1]).damage_dealt == 6
    _, hero, foe = fight(LONGSWORD)
    # 1d8 of 1, + 3 = 4.
    assert strike(hero, foe, [9, 1]).damage_dealt == 4


def test_not_a_ranged_weapon_in_two_hands(strike: Strike) -> None:
    world, hero, foe = fight(LONGBOW, apart=2)
    # 1d8 of 1, + 3 = 4.
    assert strike(hero, foe, [9, 1], world=world).damage_dealt == 4
