"""Sharpshooter (XPHB 207): "Being within 5 feet of an enemy doesn't impose
Disadvantage on your attack rolls with Ranged weapons. Attacking at long range
doesn't impose Disadvantage on your attack rolls with Ranged weapons."

The hero has Dexterity 16 and level 5: a longbow, 150/600 feet, at +6 for 1d8 + 3
against AC 15, so a 9 hits. An attack with Disadvantage would throw two d20s, and
the script holds one.
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.sharpshooter import Sharpshooter
from golden_harness import Strike
from interaction_fixtures import WEAPON, Hindered
from weapon_fixtures import DAGGER, LONGBOW


def fight(
    *cells: int, weapon: Weapon = LONGBOW, dexterity: int = 16, trained: bool = True
) -> tuple[World, Creature, list[Creature]]:
    """The hero at 0 and a foe at each of `cells`."""
    hero = fighter("Hero", weapon, seat=HERO, dexterity=dexterity)
    foes = [fighter(f"Foe {cell}", cell=cell) for cell in cells]
    if trained:
        hero.attach(Sharpshooter(hero))
    return seated([hero], foes), hero, foes


@pytest.mark.parametrize(
    "cells",
    [
        (1,),  # 5 feet away
        (31,),  # 155 feet away
        (31, 1),  # 155 feet away, with another at 5
    ],
)
def test_one_d20_is_thrown(strike: Strike, cells: tuple[int, ...]) -> None:
    world, hero, foes = fight(*cells)
    # 9 + 6 = 15 hits; 5 + 3 = 8.
    struck = strike(hero, foes[0], [9, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8}


@pytest.mark.parametrize("cells", [(1,), (31,)])
def test_without_the_feat_two_are(strike: Strike, cells: tuple[int, ...]) -> None:
    world, hero, foes = fight(*cells, trained=False)
    # The lower: 2 + 6 = 8 misses.
    assert strike(hero, foes[0], [9, 2], world=world).damage_dealt == 0


def test_a_critical_hit_doubles_the_die_alone(strike: Strike) -> None:
    world, hero, foes = fight(1)
    # 5 + 6 + 3 = 14.
    assert strike(hero, foes[0], [20, 5, 6], world=world).damage_dealt == 14


def test_a_thrown_melee_weapon_is_no_ranged_weapon(strike: Strike) -> None:
    # A dagger thrown 25 feet, past its 20, throws two: 2 + 6 = 8 misses.
    world, hero, foes = fight(5, weapon=DAGGER)
    assert strike(hero, foes[0], [9, 2], world=world).damage_dealt == 0


def test_any_other_disadvantage_stands(strike: Strike) -> None:
    world, hero, foes = fight(1)
    hero.attach(Hindered(hero))
    # The lower: 2 + 6 = 8 misses.
    assert strike(hero, foes[0], [9, 2], world=world).damage_dealt == 0
    # Dexterity 10 is too little for a Heavy weapon: 2 + 3 = 5 misses.
    world, hero, foes = fight(1, dexterity=10)
    assert strike(hero, foes[0], [19, 2], world=world).damage_dealt == 0
