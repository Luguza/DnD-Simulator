"""Chained attacks: what one attack leaves behind for the next.

Rules: XPHB 128 "Sneak Attack" (once per turn); XPHB 129 "Uncanny Dodge" (a
Reaction); XPHB 51 "Rage"; XPHB "Dropping to 0 Hit Points" and Rules Glossary
"Temporary Hit Points", "Stunned", "Unconscious".

The Rogue: Dexterity 16 (+3), proficiency +3, a rapier at +6 for 1d8 + 3,
Sneak Attack 3d6, attacking with Advantage. The Fighter: Strength 18 (+4), a
greatsword at +7 for 2d6 + 4 Slashing; on `HIT` (10, then 3 and 4) it hits AC
15 or less for 11. Targets have 60 hit points unless they say otherwise.
"""

from typing import Final

import pytest

from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.restrained import Restrained
from dndsim.conditions.stunned import Stunned
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.attack import resolve_attack
from dndsim.engine.damage import resolve_damage
from dndsim.rules.enums import ActionCost, DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import (
    RAGING,
    SNEAK,
    WEAPON,
    Graze,
    Policy,
    Unseen,
    creature,
    dodge,
    dummy,
    fighter,
    rage,
    raging,
    sneak,
)
from weapon_fixtures import DAGGER, GREATSWORD, RAPIER

HIT: Final = [10, 3, 4]


def rogue(*, advantage: bool = True) -> Creature:
    attacker = creature("Rogue", dexterity=16, weapon=RAPIER)
    sneak(attacker)
    if advantage:
        attacker.attach(Unseen(attacker))
    return attacker


def rager(*, temp_hp: int = 0) -> Creature:
    target = creature("Rager", cell=1, strength=16, ac=None)
    rage(target)
    target.temp_hp = temp_hp
    return target


def test_a_miss_leaves_sneak_attack_for_the_next_hit(strike: Strike) -> None:
    attacker, target = rogue(), dummy()
    # max(2, 5) + 6 = 11 misses; then 18 hits for 8 + (4 + 5 + 6) = 23.
    assert strike(attacker, target, [2, 5]).damage_dealt == 0
    assert strike(attacker, target, [12, 12, 5, 4, 5, 6]).damage_dealt == 23


def test_a_critical_hit_after_sneak_attack_doubles_only_the_weapon(
    strike: Strike,
) -> None:
    attacker, target = rogue(), dummy()
    first = strike(attacker, target, [12, 12, 5, 4, 5, 6])
    # Sneak Attack is spent this turn: 2d8 (4 + 4) + 3 = 11, nothing else.
    second = strike(attacker, target, [20, 1, 4, 4])
    assert first.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert second.parts_by_source == {WEAPON: 11}
    assert target.hp == 60 - 23 - 11


def test_advantage_regained_mid_turn_still_finds_sneak_attack(strike: Strike) -> None:
    attacker, target = rogue(advantage=False), dummy()
    poisoned = Poisoned(attacker)
    attacker.effects.apply(poisoned)
    target.effects.apply(Restrained(target))
    # Poisoned cancels Restrained's Advantage: 12 + 6 = 18 hits for 5 + 3 = 8.
    first = strike(attacker, target, [12, 5])
    attacker.effects.remove(poisoned)
    # Advantage now: 8 + (1 + 1 + 1) = 11.
    second = strike(attacker, target, [12, 1, 5, 1, 1, 1])
    assert first.parts_by_source == {WEAPON: 8}
    assert second.parts_by_source == {WEAPON: 8, SNEAK: 3}


def test_sneak_attack_spent_on_ones_own_turn_returns_on_anothers(
    strike: Strike,
) -> None:
    attacker, target = rogue(), dummy()
    strike(attacker, target, [12, 12, 5, 4, 5, 6])
    # An opportunity attack on the target's turn is on another turn: 8 + 6 = 14.
    attacker.dispatcher.resets.turn_started(own=False)
    struck = strike(attacker, target, [12, 12, 5, 2, 2, 2])
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 6}


def test_rage_damage_follows_each_attacks_own_ability(strike: Strike) -> None:
    attacker = creature(
        "Barbarian", strength=16, dexterity=18, ac=None, weapon=GREATSWORD
    )
    rage(attacker)
    target = dummy()
    # Greatsword with Strength: 10 + 6 = 16 hits, 3 + 4 + 3 = 10 and Rage +2.
    # Dagger with Dexterity +4: 10 + 7 = 17 hits, 3 + 4 = 7 and no Rage Damage.
    # Greatsword again: the Rage Damage is back.
    first = strike(attacker, target, HIT)
    second = strike(attacker, target, [10, 3], weapon=DAGGER)
    third = strike(attacker, target, HIT)
    assert first.parts_by_source == {WEAPON: 10, RAGING: 2}
    assert second.parts_by_source == {WEAPON: 7}
    assert third.parts_by_source == {WEAPON: 10, RAGING: 2}


def test_one_reaction_dodges_the_first_of_two_hits_on_a_rager(
    strike: Strike,
) -> None:
    attacker, target = fighter(), rager()
    dodge(target, Policy())
    # 11 halved 5 resisted 2; then 11 resisted 5.
    assert strike(attacker, target, HIT).damage_dealt == 2
    assert strike(attacker, target, HIT).damage_dealt == 5
    assert target.hp == 53


def test_a_reaction_kept_on_the_first_hit_dodges_the_second(strike: Strike) -> None:
    attacker, target = fighter(), rager()
    policy = Policy(allows=False)
    dodge(target, policy)
    # Refused: 11 resisted 5. Then taken: 11 halved 5, resisted 2.
    assert strike(attacker, target, HIT).damage_dealt == 5
    policy.answer = True
    assert strike(attacker, target, HIT).damage_dealt == 2
    assert target.hp == 53
    assert not target.economy.can_spend(ActionCost.REACTION)


def test_a_miss_before_a_hit_leaves_the_reaction(strike: Strike) -> None:
    attacker, target = fighter(), dummy()
    attacker.attach(Graze(attacker))
    dodge(target, Policy())
    # 2 + 7 = 9 misses: Graze's 3, no hit's, taken whole. Then 11 halved 5.
    assert strike(attacker, target, [2]).damage_dealt == 3
    assert strike(attacker, target, HIT).damage_dealt == 5
    assert target.hp == 52


def test_sneak_attack_into_uncanny_dodge_then_neither(strike: Strike) -> None:
    attacker, target = rogue(), dummy()
    dodge(target, Policy())
    # 8 + 15 = 23 halved 11; then 8, with Sneak Attack and the Reaction spent.
    assert strike(attacker, target, [12, 12, 5, 4, 5, 6]).damage_dealt == 11
    assert strike(attacker, target, [12, 12, 5]).damage_dealt == 8
    assert target.hp == 41


def test_stunned_ends_the_rage_between_two_hits(strike: Strike) -> None:
    attacker, target = fighter(), rager()
    # 11 resisted 5. Stunned Incapacitates, ending the Rage; the next attack has
    # Advantage, max(3, 10) + 7 = 17 hits, and 11 lands whole.
    assert strike(attacker, target, HIT).damage_dealt == 5
    target.effects.apply(Stunned(target))
    assert not raging(target)
    assert strike(attacker, target, [3, *HIT]).damage_dealt == 11
    assert target.hp == 44


def test_temporary_hit_points_run_out_across_two_hits(strike: Strike) -> None:
    attacker, target = fighter(), rager(temp_hp=6)
    # 11 resisted 5 off 6 temporary; 11 resisted 5: 1 temporary, then 4 off 60.
    strike(attacker, target, HIT)
    assert (target.temp_hp, target.hp) == (1, 60)
    strike(attacker, target, HIT)
    assert (target.temp_hp, target.hp) == (0, 56)


def downed_hero(strike: Strike, attacker: Creature, *, hp: int) -> Creature:
    """A character dropped to 0 by two hits: 1 + 1 + 4 = 6, then 11."""
    target = creature("Hero", cell=1, hp=hp, player_character=True)
    strike(attacker, target, [10, 1, 1])
    strike(attacker, target, HIT)
    assert (target.hp, target.dead) == (0, False)
    return target


def test_a_character_dropped_then_burned_and_critted_dies(strike: Strike) -> None:
    attacker = fighter()
    # 6 leaves 6 of 12; 11 drops it with 5 over, short of 12.
    target = downed_hero(strike, attacker, hp=12)
    # 6 Fire from no attack at 0 hit points: one failed death save.
    resolve_damage(target, {DamageType.FIRE: 6}, rng=ScriptedRng([]))
    assert target.death_save_failures == 1
    # Unconscious gives Advantage; a natural 20 is a Critical Hit, 4d6 of 1s
    # + 4 = 8, short of 12: two failures, three, dead.
    struck = strike(attacker, target, [20, 1, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert target.dead


def test_damage_at_0_hit_points_past_the_maximum_kills(strike: Strike) -> None:
    attacker = fighter()
    # 6 leaves 4 of 10; 11 drops it with 7 over, short of 10.
    target = downed_hero(strike, attacker, hp=10)
    # A natural 20: 4d6 of 2s + 4 = 12 at 0 hit points is at least the 10
    # maximum: dead, not two failures.
    strike(attacker, target, [20, 1, 2, 2, 2, 2])
    assert target.dead
    assert target.death_save_failures == 0


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="ROADMAP.md § The W0 debt register #40"
)
def test_a_hit_on_an_unconscious_character_within_5_feet_is_two_failures(
    strike: Strike,
) -> None:
    attacker = fighter()
    target = downed_hero(strike, attacker, hp=12)
    # max(3, 10) + 7 = 17 hits from 5 feet: XPHB "Unconscious" makes it a
    # Critical Hit, which is two failures. The dice are not checked spent: the
    # approximation rolls 2d6 where the rules roll 4d6.
    resolve_attack(attacker, target, rng=ScriptedRng([3, 10, 1, 1, 1, 1]))
    assert target.death_save_failures == 2


def test_massive_damage_kills_a_character_outright(strike: Strike) -> None:
    target = creature("Hero", cell=1, hp=10, player_character=True)
    # 4d6 of 6s + 4 = 28 against 10: 18 left over is at least the 10 maximum.
    strike(fighter(), target, [20, 6, 6, 6, 6])
    assert target.dead


def test_a_monster_at_0_hit_points_dies(strike: Strike) -> None:
    target = dummy(hp=10)
    # 11 against 10: a creature that makes no death saving throws dies.
    strike(fighter(), target, HIT)
    assert target.dead
