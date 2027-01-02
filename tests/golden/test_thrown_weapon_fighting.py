"""Thrown Weapon Fighting (XPHB 210): "When you hit with a ranged attack roll using a
weapon that has the Thrown property, you gain a +2 bonus to the damage roll."

The hero has Strength 16 and Dexterity 16: +6 against AC 15, so a 9 hits, for the
weapon's die + 3. At 10 feet a Melee weapon is thrown, at 5 it is swung.
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.thrown_weapon_fighting import ThrownWeaponFighting
from dndsim.features.perturbation import Perturbation
from golden_harness import Strike
from weapon_fixtures import DART, HANDAXE, LONGBOW


def fight(weapon: Weapon, *, apart: int = 2) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", weapon, seat=HERO, strength=16, dexterity=16)
    foe = fighter("Foe", cell=apart)
    hero.attach(ThrownWeaponFighting(hero))
    return seated([hero], [foe]), hero, foe


@pytest.mark.parametrize("weapon", [HANDAXE, DART])
def test_a_throw_deals_two_more(strike: Strike, weapon: Weapon) -> None:
    world, hero, foe = fight(weapon)
    # 4 + 3 + 2 = 9, a Melee weapon or a Ranged one.
    assert strike(hero, foe, [9, 4], world=world).damage_dealt == 9


def test_a_critical_hit_adds_the_two_once(strike: Strike) -> None:
    world, hero, foe = fight(HANDAXE)
    # 2d6, 5 + 4, + 3 + 2 = 14.
    assert strike(hero, foe, [20, 5, 4], world=world).damage_dealt == 14


def test_neither_a_swing_nor_a_shot(strike: Strike) -> None:
    # 4 + 3 = 7: a melee attack roll, and a weapon without the property.
    for weapon, apart in ((HANDAXE, 1), (LONGBOW, 2)):
        world, hero, foe = fight(weapon, apart=apart)
        assert strike(hero, foe, [9, 4], world=world).damage_dealt == 7


def test_the_profile() -> None:
    _, hero, _ = fight(HANDAXE)
    # The quote's +2.
    profile = ThrownWeaponFighting.BUFF_PROFILE.of(ThrownWeaponFighting(hero))
    assert profile == Perturbation(damage_per_hit=2)
