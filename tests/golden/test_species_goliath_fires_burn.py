"""Fire's Burn (XPHB 192): "When you hit a target with an attack roll and deal damage
to it, you can also deal 1d10 Fire damage to that target", as often as the Proficiency
Bonus between Long Rests.

The Goliath is level 5 with Strength 16: a longsword at +6 for 1d8 + 3 against AC 15, so
an 8 misses and a 9 hits, and three uses. The foe has 60 hit points. What follows an
attack is rolled on the world's script.
"""

import pytest
from gate_fixtures import arm, hero_of
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.features.species.goliath.fires_burn import FiresBurn
from dndsim.features.species.goliath.giant_ancestry import GiantAncestry
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import Immune, Resists, dummy
from weapon_fixtures import LONGBOW, LONGSWORD


def fight(
    *rolls: int, hp: int = 60, declines: bool = False, pool: bool = True
) -> tuple[Creature, Creature, ScriptedRng]:
    hero, foe = hero_of(5, strength=16, weapon=LONGSWORD), dummy(hp=hp)
    rng = ScriptedRng(rolls)
    world = seated([hero], [foe], rng)
    features = (GiantAncestry, FiresBurn) if pool else (FiresBurn,)
    arm(hero, world, [] if declines else [Entry(FiresBurn.ID)], *features)
    return hero, foe, rng


def uses(hero: Creature) -> int:
    return hero.resources[GiantAncestry.ID].current


def test_a_hit_burns_for_a_use(strike: Strike) -> None:
    hero, foe, rng = fight(7)
    # 4 + 3 = 7 from the sword, and 7 from the d10: 60 - 7 - 7.
    assert strike(hero, foe, [9, 4]).damage_dealt == 7
    assert (foe.hp, uses(hero)) == (46, 2)
    assert rng.exhausted


def test_a_critical_hit_rolls_two_dice(strike: Strike) -> None:
    hero, foe, rng = fight(7, 10)
    strike(hero, foe, [20, 1, 2])
    # 60 - (1 + 2 + 3) - (7 + 10).
    assert foe.hp == 37
    assert rng.exhausted


def test_it_is_fire(strike: Strike) -> None:
    hero, foe, _ = fight(7)
    foe.attach(Resists(foe, DamageType.FIRE))
    strike(hero, foe, [9, 4])
    # 60 - 7 - 7 // 2.
    assert foe.hp == 50


def test_every_hit_of_a_turn_until_the_uses_are_gone(strike: Strike) -> None:
    hero, foe, rng = fight(1, 2, 3)
    for _ in range(4):
        strike(hero, foe, [9, 1])
    # Four hits for 1 + 3 = 4, and 1, 2 and 3 from three uses: 60 - 16 - 6.
    assert (foe.hp, uses(hero)) == (38, 0)
    assert rng.exhausted


def test_a_ranged_attack_too(strike: Strike) -> None:
    hero, foe = hero_of(5, weapon=LONGBOW), dummy()
    world = seated([hero], [foe], ScriptedRng([5]))
    arm(hero, world, [Entry(FiresBurn.ID)], GiantAncestry, FiresBurn)
    # +3 by Dexterity 10, and Disadvantage beside an enemy: 12 hits for 1d8 + 0.
    strike(hero, foe, [12, 12, 2], world=world)
    # 60 - 2 - 5.
    assert foe.hp == 53


@pytest.mark.parametrize("case", ["miss", "no damage", "killed", "declined"])
def test_nothing_is_spent_otherwise(strike: Strike, case: str) -> None:
    hero, foe, _ = fight(hp=7 if case == "killed" else 60, declines=case == "declined")
    if case == "no damage":
        foe.attach(Immune(foe, DamageType.SLASHING))
    # 8 + 6 = 14 misses; 9 hits for 4 + 3 = 7.
    strike(hero, foe, [8] if case == "miss" else [9, 4])
    # 60, 60, 7 - 7 and 60 - 7; no d10 is rolled, and the three uses are left.
    assert foe.hp == {"killed": 0, "declined": 53}.get(case, 60)
    assert uses(hero) == 3


def test_nothing_without_the_pool(strike: Strike) -> None:
    hero, foe, _ = fight(pool=False)
    strike(hero, foe, [9, 4])
    # 60 - (4 + 3).
    assert foe.hp == 53
