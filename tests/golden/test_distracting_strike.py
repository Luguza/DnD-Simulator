"""Distracting Strike (XPHB 95): "Add the Superiority Die roll to the attack's damage
roll. The next attack roll against the target by an attacker other than you has
Advantage if the attack is made before the start of your next turn."

The Battle Master is level 5: +6 with a longsword against AC 15, so a 9 hits, for
1d8 + 3; and four d8s. Its ally has Strength 16 and a longsword too, as good.
"""

from battle_master_fixtures import dice, fight, one
from mastery_fixtures import HERO, LATER, at

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.distracting_strike import (
    DistractingStrike,
)
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Ability, Outcome
from golden_harness import Strike
from interaction_fixtures import WEAPON
from weapon_fixtures import LONGSWORD


def three() -> tuple[World, Creature, Creature, Creature]:
    strong = {Ability.STRENGTH: 16}
    ally = one("Ally", cell=2, seat=LATER, scores=strong, weapon=LONGSWORD)
    world, hero, foe = fight(DistractingStrike, allies=[ally])
    return world, hero, ally, foe


def test_the_next_attack_of_another_has_advantage(strike: Strike) -> None:
    _, hero, ally, foe = three()
    # 5 + 3 = 8, and 4.
    struck = strike(hero, foe, [9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, DistractingStrike.ID: 4}
    assert dice(hero) == 3
    # The higher of 2 and 9 hits: 5 + 3 = 8. Then one d20, whose 8 misses.
    assert strike(ally, foe, [2, 9, 5]).damage_dealt == 8
    assert strike(ally, foe, [8]).outcome is Outcome.MISS


def test_a_miss_uses_it_up_too(strike: Strike) -> None:
    _, hero, ally, foe = three()
    strike(hero, foe, [9, 5, 4])
    # The higher of 2 and 8 misses.
    assert strike(ally, foe, [2, 8]).outcome is Outcome.MISS
    assert strike(ally, foe, [9, 5]).outcome is Outcome.HIT


def test_the_owner_s_own_neither_has_it_nor_uses_it_up(strike: Strike) -> None:
    _, hero, ally, foe = three()
    strike(hero, foe, [9, 5, 4])
    # One d20: 8 + 6 = 14 misses.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    assert strike(ally, foe, [2, 9, 5]).outcome is Outcome.HIT


def test_two_hits_distract_for_one_attack(strike: Strike) -> None:
    _, hero, ally, foe = three()
    for _ in range(2):
        strike(hero, foe, [9, 5, 4])
    strike(ally, foe, [2, 9, 5])
    # One d20: "the next attack roll" after either is the one just made.
    assert strike(ally, foe, [9, 5]).outcome is Outcome.HIT


def test_until_the_start_of_the_owner_s_next_turn(strike: Strike) -> None:
    world, hero, ally, foe = three()
    strike(hero, foe, [9, 5, 4])
    at(world, 1, LATER)
    assert foe.effects
    at(world, 2, HERO)
    assert strike(ally, foe, [9, 5]).outcome is Outcome.HIT


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    _, hero, _, foe = three()
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 5, 6, 4, 2])
    assert struck.parts_by_source == {WEAPON: 14, DistractingStrike.ID: 6}


def test_not_when_the_policy_declines(strike: Strike) -> None:
    ally = one("Ally", cell=2, scores={Ability.STRENGTH: 16}, weapon=LONGSWORD)
    _, hero, foe = fight(DistractingStrike, allies=[ally], entries=[])
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert strike(ally, foe, [9, 5]).outcome is Outcome.HIT
    assert dice(hero) == 4


def test_the_profile() -> None:
    _, hero, _ = fight(DistractingStrike)
    assert DistractingStrike.DEBUFF_PROFILE is not None
    feature = DistractingStrike(hero)
    assert DistractingStrike.DEBUFF_PROFILE.of(feature) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
