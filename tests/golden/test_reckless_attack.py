"""Reckless Attack (XPHB 52): "When you make your first attack roll on your turn, you
can decide to attack recklessly. Doing so gives you Advantage on attack rolls using
Strength until the start of your next turn, but attack rolls against you have
Advantage during that time."

Everybody is level 5 with AC 15. The hero has Strength 16: a greatsword at +6 for
2d6 + 3, so an 8 misses and a 9 hits. The foe has Strength 10: a longsword at +3 for
1d8, so an 11 misses and a 12 hits.
"""

from mastery_fixtures import FOES, HERO, at, fighter, seated

from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.reckless import Reckless
from dndsim.features.classes.barbarian.reckless_attack import RecklessAttack
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from interaction_fixtures import Policy
from weapon_fixtures import GREATSWORD, LONGSWORD, RAPIER


def fight(
    weapon: Weapon = GREATSWORD, *, dexterity: int = 10, takes: bool = True
) -> tuple[World, Creature, Creature, Policy]:
    """The hero's turn in round 1."""
    hero = fighter("Hero", weapon, seat=HERO, strength=16, dexterity=dexterity)
    foe = fighter("Foe", LONGSWORD, cell=1)
    world = seated([hero], [foe])
    policy = Policy(allows=takes)
    hero.dispatcher.bind(gate=policy)
    hero.attach(RecklessAttack(hero))
    return world, hero, foe, policy


def test_every_strength_attack_has_advantage_until_the_next_turn(
    strike: Strike,
) -> None:
    world, hero, foe, policy = fight()
    # The higher of 2 and 9 hits, on the attack it is used on: 4 + 5 + 3 = 12.
    assert strike(hero, foe, [2, 9, 4, 5]).damage_dealt == 12
    # And on the next: 1 + 1 + 3 = 5.
    assert strike(hero, foe, [9, 2, 1, 1]).damage_dealt == 5
    # And on the foe's turn.
    at(world, 1, FOES)
    assert strike(hero, foe, [2, 9, 1, 1]).damage_dealt == 5
    policy.takes = False
    at(world, 2, HERO)
    assert Reckless.of(hero) is None
    # One d20: 9 + 6 = 15 hits.
    assert strike(hero, foe, [9, 1, 1]).damage_dealt == 5


def test_attacks_against_the_hero_have_advantage_for_as_long(strike: Strike) -> None:
    world, hero, foe, _ = fight()
    # One d20 before: 11 + 3 = 14 misses.
    assert strike(foe, hero, [11]).outcome is Outcome.MISS
    strike(hero, foe, [2, 8])
    at(world, 1, FOES)
    # The higher of 2 and 12 hits, for 1d8.
    assert strike(foe, hero, [2, 12, 6]).damage_dealt == 6
    at(world, 1, FOES, TurnPhase.END)
    assert strike(foe, hero, [2, 12, 6]).damage_dealt == 6
    at(world, 2, HERO)
    assert strike(foe, hero, [12, 6]).damage_dealt == 6


def test_a_critical_hit_on_either_die(strike: Strike) -> None:
    _, hero, foe, _ = fight()
    # 4d6 of 2s + 3 = 11.
    struck = strike(hero, foe, [3, 20, 2, 2, 2, 2])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 11


def test_declined_at_the_first_roll_it_is_not_offered_until_the_next_turn(
    strike: Strike,
) -> None:
    world, hero, foe, policy = fight(takes=False)
    # One d20 each, on a miss too: 8 + 6 = 14.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    policy.takes = True
    assert strike(hero, foe, [9, 1, 1]).damage_dealt == 5
    assert Reckless.of(hero) is None
    at(world, 2, HERO)
    assert strike(hero, foe, [2, 9, 1, 1]).damage_dealt == 5


def test_it_is_not_offered_on_another_creature_s_turn(strike: Strike) -> None:
    world, hero, foe, _ = fight()
    at(world, 1, FOES)
    # One d20: 9 + 6 = 15 hits, 1 + 1 + 3 = 5.
    assert strike(hero, foe, [9, 1, 1]).damage_dealt == 5
    assert Reckless.of(hero) is None
    # Nor is that the first attack roll of the hero's own turn.
    at(world, 2, HERO)
    assert strike(hero, foe, [2, 9, 1, 1]).damage_dealt == 5


def test_a_dexterity_attack_can_use_it_and_has_no_advantage(strike: Strike) -> None:
    _, hero, foe, _ = fight(RAPIER, dexterity=18)
    # Dexterity +4 and +3: one d20, 8 + 7 = 15 hits for 5 + 4 = 9, twice.
    assert strike(hero, foe, [8, 5]).damage_dealt == 9
    assert strike(hero, foe, [8, 5]).damage_dealt == 9
    # A Strength attack after it has: 1 + 1 + 3 = 5.
    second = strike(hero, foe, [2, 9, 1, 1], weapon=GREATSWORD)
    assert second.damage_dealt == 5
    # And the foe has: the higher of 2 and 12 hits.
    assert strike(foe, hero, [2, 12, 6]).damage_dealt == 6


def test_the_profile_is_advantage_both_ways() -> None:
    _, hero, _, _ = fight()
    assert RecklessAttack.BUFF_PROFILE is not None
    assert RecklessAttack.BUFF_PROFILE.of(RecklessAttack(hero)) == Perturbation(
        advantage=True,
        advantage_against=True,
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
