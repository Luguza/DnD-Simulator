"""Dueling (XPHB 209): "When you're holding a Melee weapon in one hand and no other
weapons, you gain a +2 bonus to damage rolls with that weapon."

The hero has Strength 16 and Dexterity 16: every attack here is at +6 against AC 15,
so a 9 hits, for the weapon's die + 3.
"""

from dataclasses import replace

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.world import World
from dndsim.features.feats.dueling import Dueling
from dndsim.features.perturbation import Perturbation
from golden_harness import Strike
from weapon_fixtures import DAGGER, GREATSWORD, HANDAXE, LONGBOW, LONGSWORD, SHORTSWORD

IN_TWO_HANDS = replace(LONGSWORD, damage=Dice(1, 10))


def fight(
    *held: Weapon, shield: bool = False, apart: int = 1
) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", *held, seat=HERO, strength=16, dexterity=16)
    hero.shield = shield
    foe = fighter("Foe", cell=apart)
    hero.attach(Dueling(hero))
    return seated([hero], [foe]), hero, foe


@pytest.mark.parametrize("shield", [False, True])
def test_one_weapon_in_one_hand_deals_two_more(strike: Strike, shield: bool) -> None:
    _, hero, foe = fight(LONGSWORD, shield=shield)
    # 5 + 3 + 2 = 10; a Shield is no weapon.
    assert strike(hero, foe, [9, 5]).damage_dealt == 10


def test_a_critical_hit_adds_the_two_once(strike: Strike) -> None:
    _, hero, foe = fight(LONGSWORD)
    # 2d8, 5 + 4, + 3 + 2 = 14.
    assert strike(hero, foe, [20, 5, 4]).damage_dealt == 14


def test_a_melee_weapon_thrown_is_still_that_weapon(strike: Strike) -> None:
    world, hero, foe = fight(HANDAXE, apart=2)
    # 5 + 3 + 2 = 10.
    assert strike(hero, foe, [9, 5], world=world).damage_dealt == 10


@pytest.mark.parametrize("held", [(IN_TWO_HANDS,), (SHORTSWORD, DAGGER)])
def test_nothing_in_two_hands_or_beside_another_weapon(
    strike: Strike, held: tuple[Weapon, ...]
) -> None:
    _, hero, foe = fight(*held)
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8


def test_nothing_with_a_two_handed_weapon(strike: Strike) -> None:
    _, hero, foe = fight(GREATSWORD)
    # 2d6, 5 + 4, + 3 = 12.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12


def test_nothing_with_a_ranged_weapon_or_an_unarmed_strike(strike: Strike) -> None:
    world, hero, foe = fight(LONGBOW, apart=2)
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5], world=world).damage_dealt == 8
    _, hero, foe = fight(LONGSWORD)
    # 1 + 3 = 4: the damage roll is not with the sword.
    assert strike(hero, foe, [9], weapon=UNARMED_STRIKE).damage_dealt == 4


def test_the_profile() -> None:
    _, hero, _ = fight(LONGSWORD)
    # The quote's +2.
    assert Dueling.BUFF_PROFILE.of(Dueling(hero)) == Perturbation(damage_per_hit=2)
