"""Frost's Chill (XPHB 192): "When you hit a target with an attack roll and deal damage
to it, you can also deal 1d6 Cold damage to that target and reduce its Speed by 10 feet
until the start of your next turn", as often as the Proficiency Bonus between Long
Rests.

The Goliath is level 5 with Strength 16: a longsword at +6 for 1d8 + 3 against AC 15, so
an 8 misses and a 9 hits, and three uses. The foe has 60 hit points and a Speed of 30
feet. What follows an attack is rolled on the world's script.
"""

import pytest
from gate_fixtures import arm, hero_of
from mastery_fixtures import FOES, HERO, at, seated

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.mastery.slow import Slowed
from dndsim.features.species.goliath.frosts_chill import FrostsChill
from dndsim.features.species.goliath.giant_ancestry import GiantAncestry
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import Immune, Resists, dummy
from weapon_fixtures import LONGSWORD


def fight(
    *rolls: int, declines: bool = False
) -> tuple[World, Creature, Creature, ScriptedRng]:
    hero, foe = hero_of(5, strength=16, weapon=LONGSWORD), dummy()
    foe.initiative = FOES
    rng = ScriptedRng(rolls)
    world = seated([hero], [foe], rng)
    entries = [] if declines else [Entry(FrostsChill.ID)]
    arm(hero, world, entries, GiantAncestry, FrostsChill)
    return world, hero, foe, rng


def uses(hero: Creature) -> int:
    return hero.resources[GiantAncestry.ID].current


def test_a_hit_chills_until_the_goliath_s_next_turn_starts(strike: Strike) -> None:
    world, hero, foe, _ = fight(5)
    strike(hero, foe, [9, 4])
    # 60 - (4 + 3) - 5, one of three uses, and 30 - 10 feet.
    assert (foe.hp, uses(hero), foe.speed_ft) == (48, 2, 20)
    at(world, 1, FOES, TurnPhase.END)
    assert foe.speed_ft == 20
    at(world, 2, HERO)
    assert foe.speed_ft == 30


def test_a_critical_hit_rolls_two_dice(strike: Strike) -> None:
    _, hero, foe, rng = fight(5, 6)
    strike(hero, foe, [20, 1, 2])
    # 60 - (1 + 2 + 3) - (5 + 6), and 30 - 10 feet.
    assert (foe.hp, foe.speed_ft) == (43, 20)
    assert rng.exhausted


def test_it_is_cold(strike: Strike) -> None:
    _, hero, foe, _ = fight(5)
    foe.attach(Resists(foe, DamageType.COLD))
    strike(hero, foe, [9, 4])
    # 60 - 7 - 5 // 2.
    assert foe.hp == 51


def test_a_second_chill_takes_no_more_speed_but_slow_does(strike: Strike) -> None:
    _, hero, foe, _ = fight(1, 2)
    strike(hero, foe, [9, 1])
    strike(hero, foe, [9, 1])
    # 60 - 4 - 1 - 4 - 2, 3 - 2 uses, and still 30 - 10 feet.
    assert (foe.hp, uses(hero), foe.speed_ft) == (49, 1, 20)
    foe.effects.apply(Slowed(foe))
    # Another effect, with 10 feet of its own.
    assert foe.speed_ft == 10


@pytest.mark.parametrize("case", ["miss", "no damage", "declined", "no use"])
def test_nothing_otherwise(strike: Strike, case: str) -> None:
    _, hero, foe, _ = fight(declines=case == "declined")
    if case == "no damage":
        foe.attach(Immune(foe, DamageType.SLASHING))
    if case == "no use":
        hero.resources.spend(GiantAncestry.ID, 3)
    # 8 + 6 = 14 misses; 9 hits.
    strike(hero, foe, [8] if case == "miss" else [9, 4])
    # No d6 is rolled, the Speed is 30 feet and every use that was left still is.
    assert foe.speed_ft == 30
    assert uses(hero) == (0 if case == "no use" else 3)
