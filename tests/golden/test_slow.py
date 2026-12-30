"""Slow (XPHB 214): "If you hit a creature with this weapon and deal damage to it,
you can reduce its Speed by 10 feet until the start of your next turn. If the
creature is hit more than once by weapons that have this property, the Speed
reduction doesn't exceed 10 feet."

The archers have Dexterity 16: a longbow at +6 for 1d8 + 3 against AC 15, so an 8
misses and a 9 hits. The foe, 30 feet away, has a Speed of 30 feet.
"""

from mastery_fixtures import FOES, HERO, LATER, at, fighter, seated

from dndsim.core.timeline import TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.mastery.slow import Slow
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import Immune
from weapon_fixtures import LONGBOW


def fight(*, masters: bool = True) -> tuple[World, Creature, Creature, Creature]:
    """The hero, the second archer, and the foe."""
    hero = fighter("Hero", LONGBOW, seat=HERO, dexterity=16, masters=masters)
    other = fighter("Other", LONGBOW, seat=LATER, dexterity=16, cell=12)
    foe = fighter("Foe", cell=6)
    for one in (hero, other):
        one.attach(Slow(one))
    return seated([hero, other], [foe]), hero, other, foe


def test_a_hit_slows_until_the_archer_s_next_turn_starts(strike: Strike) -> None:
    world, hero, _, foe = fight()
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5], world=world).damage_dealt == 8
    assert foe.speed_ft == 20
    at(world, 1, LATER, TurnPhase.END)
    assert foe.speed_ft == 20
    at(world, 2, HERO)
    assert foe.speed_ft == 30


def test_a_second_hit_slows_no_more_and_each_lasts_its_time(strike: Strike) -> None:
    world, hero, other, foe = fight()
    strike(hero, foe, [9, 5], world=world)
    strike(hero, foe, [9, 5], world=world)
    assert foe.speed_ft == 20
    at(world, 1, LATER)
    strike(other, foe, [9, 5], world=world)
    assert foe.speed_ft == 20
    # The hero's is over, and the other's is not.
    at(world, 2, HERO)
    assert foe.speed_ft == 20
    at(world, 2, LATER)
    assert foe.speed_ft == 30


def test_a_shorter_slow_does_not_cut_the_first_short(strike: Strike) -> None:
    world, hero, other, foe = fight()
    strike(hero, foe, [9, 5], world=world)
    at(world, 1, FOES)
    strike(other, foe, [9, 5], world=world)
    # The other's is over, and the hero's is not.
    at(world, 1, LATER)
    assert foe.speed_ft == 20
    at(world, 2, HERO)
    assert foe.speed_ft == 30


def test_no_slow_on_a_miss_unmastered_or_with_no_damage(strike: Strike) -> None:
    # 8 + 6 = 14 misses; 9 + 6 = 15 hits for nothing, then unmastered. Its Speed
    # is still 30.
    world, hero, _, foe = fight()
    strike(hero, foe, [8], world=world)
    assert foe.speed_ft == 30
    foe.attach(Immune(foe, DamageType.PIERCING))
    assert strike(hero, foe, [9, 5], world=world).damage_dealt == 0
    assert foe.speed_ft == 30
    world, hero, _, foe = fight(masters=False)
    strike(hero, foe, [9, 5], world=world)
    assert foe.speed_ft == 30
