"""Slasher (XPHB 208): "Hamstring. Once per turn when you hit a creature with an
attack that deals Slashing damage, you can reduce the Speed of that creature by 10
feet until the start of your next turn. Enhanced Critical. When you score a Critical
Hit that deals Slashing damage to a creature, it has Disadvantage on attack rolls
until the start of your next turn."

Everybody has Strength 16 and level 5: a longsword at +6 for 1d8 + 3 against AC 15,
so an 8 misses and a 9 hits. The foes have a Speed of 30 feet.
"""

from mastery_fixtures import FOES, HERO, LATER, at, fighter, seated

from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.slasher import Slasher
from dndsim.features.perturbation import Perturbation
from golden_harness import Strike
from interaction_fixtures import Reduces
from weapon_fixtures import LONGSWORD, MAUL


def fight(weapon: Weapon = LONGSWORD) -> tuple[World, Creature, Creature, Creature]:
    """The hero and another Slasher, with a foe between them."""
    hero = fighter("Hero", weapon, seat=HERO, strength=16)
    other = fighter("Other", weapon, seat=LATER, strength=16, cell=2)
    foe = fighter("Foe", LONGSWORD, strength=16, cell=1, hp=100)
    for one in (hero, other):
        one.attach(Slasher(one))
    return seated([hero, other], [foe]), hero, other, foe


def test_a_hit_hamstrings_until_the_slasher_s_next_turn(strike: Strike) -> None:
    world, hero, _, foe = fight()
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    # 30 - 10 = 20.
    assert foe.speed_ft == 20
    at(world, 1, LATER, TurnPhase.END)
    assert foe.speed_ft == 20
    at(world, 2, HERO)
    assert foe.speed_ft == 30


def test_it_is_once_a_turn_and_no_more_than_10_feet(strike: Strike) -> None:
    world, hero, other, foe = fight()
    second = fighter("Second", cell=-1)
    world.seat(second, "foes")
    strike(hero, foe, [9, 5])
    strike(hero, second, [9, 5])
    # 30 - 10 = 20, and the second foe is not slowed.
    assert (foe.speed_ft, second.speed_ft) == (20, 30)
    at(world, 1, LATER)
    strike(other, foe, [9, 5])
    assert foe.speed_ft == 20
    # The hero's is over, and the other's is not.
    at(world, 2, HERO)
    assert foe.speed_ft == 20
    at(world, 2, LATER)
    assert foe.speed_ft == 30


def test_a_critical_hit_gives_disadvantage_on_every_attack(strike: Strike) -> None:
    world, hero, other, foe = fight()
    # 5 + 6 + 3 = 14.
    assert strike(hero, foe, [20, 5, 6]).damage_dealt == 14
    at(world, 1, FOES)
    # Two d20s each, and the lower misses: 8 + 6 = 14.
    assert strike(foe, hero, [19, 8]).damage_dealt == 0
    assert strike(foe, other, [8, 19]).damage_dealt == 0
    at(world, 2, HERO)
    # One: 19 + 6 hits, for 5 + 3 = 8.
    assert strike(foe, hero, [19, 5]).damage_dealt == 8


def test_two_slashers_critical_hits_each_last_their_time(strike: Strike) -> None:
    world, hero, other, foe = fight()
    strike(hero, foe, [20, 1, 1])
    at(world, 1, LATER)
    strike(other, foe, [20, 1, 1])
    at(world, 2, HERO)
    # The other's is not over: the lower of two misses.
    assert strike(foe, hero, [19, 8]).damage_dealt == 0
    at(world, 2, LATER)
    # 5 + 3 = 8.
    assert strike(foe, hero, [19, 5]).damage_dealt == 8


def test_no_disadvantage_without_a_critical_hit(strike: Strike) -> None:
    world, hero, _, foe = fight()
    strike(hero, foe, [19, 5])
    at(world, 1, FOES)
    # One d20: 5 + 3 = 8.
    assert strike(foe, hero, [9, 5]).damage_dealt == 8


def test_nothing_on_a_miss_or_for_bludgeoning_damage(strike: Strike) -> None:
    # 8 + 6 = 14 misses.
    _, hero, _, foe = fight()
    strike(hero, foe, [8])
    assert foe.speed_ft == 30
    # A maul's 2d6 and 4d6 are Bludgeoning.
    _, hero, _, foe = fight(MAUL)
    strike(hero, foe, [20, 1, 1, 1, 1])
    assert foe.speed_ft == 30
    # 5 + 3 = 8.
    assert strike(foe, hero, [9, 5]).damage_dealt == 8


def test_the_hit_is_enough_when_the_damage_is_reduced(strike: Strike) -> None:
    _, hero, _, foe = fight()
    foe.attach(Reduces(foe, 10))
    # 5 + 3 - 10 is less than none; 30 - 10 = 20.
    assert strike(hero, foe, [9, 5]).damage_dealt == 0
    assert foe.speed_ft == 20


def test_the_profile_is_the_disadvantage() -> None:
    _, hero, _, _ = fight()
    slasher = Slasher(hero)
    assert Slasher.DEBUFF_PROFILE is not None
    assert Slasher.DEBUFF_PROFILE.of(slasher) == Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
