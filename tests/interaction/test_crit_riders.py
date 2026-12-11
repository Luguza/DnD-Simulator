"""Crit + rider: what a Critical Hit doubles when other sources ride the hit.

Rules: XPHB Rules Glossary, "Critical Hit" (the attack's damage dice twice,
modifiers once); "Advantage"; "Disadvantage". The attackers:

- the Rogue: Dexterity 16 (+3), proficiency +3, a rapier at +6 for 1d8 + 3
  Piercing, Sneak Attack 3d6;
- the Brute: Strength 16 (+3), proficiency +3, a rapier taken with Strength at
  +6 for 1d8 + 3, Rage Damage +2 and Sneak Attack 3d6 — both columns read at
  level 5, which no real multiclass has, so both riders can meet one hit;
- the Barbarian: the Brute with a greatsword, 2d6 + 3 Slashing at +6;
- the Fighter: Strength 18 (+4), a greatsword at +7 for 2d6 + 4 Slashing.

The dummy has AC 15 and 60 hit points.
"""

from typing import Final

import pytest

from dndsim.conditions.paralyzed import Paralyzed
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.prone import Prone
from dndsim.conditions.restrained import Restrained
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.attack import resolve_attack
from dndsim.engine.world import World
from dndsim.rules.enums import ActionCost, DamageType, Outcome
from golden_harness import Strike, TallyContexts
from interaction_fixtures import (
    RAGING,
    SNEAK,
    WEAPON,
    Flaming,
    Graze,
    Hindered,
    Policy,
    Resists,
    Searing,
    Unseen,
    Vulnerable,
    creature,
    dodge,
    dummy,
    fighter,
    rage,
    sneak,
)
from weapon_fixtures import GREATSWORD, LONGBOW, RAPIER

FLAMING: Final = Flaming.ID
SEARING: Final = Searing.ID
GRAZE: Final = Graze.ID


def rogue(*, advantage: bool = True) -> Creature:
    attacker = creature("Rogue", dexterity=16, weapon=RAPIER)
    sneak(attacker)
    if advantage:
        attacker.attach(Unseen(attacker))
    return attacker


def brute() -> Creature:
    attacker = creature("Brute", strength=16, weapon=RAPIER, ac=None)
    sneak(attacker)
    attacker.attach(Unseen(attacker))
    rage(attacker)
    return attacker


def barbarian() -> Creature:
    attacker = creature("Barbarian", strength=16, weapon=GREATSWORD, ac=None)
    rage(attacker)
    return attacker


def test_sneak_attack_dice_double_and_a_flat_rider_does_not(strike: Strike) -> None:
    attacker = rogue()
    attacker.attach(Searing(attacker))
    # Natural 20: rapier 2d8 (1 + 1) + 3 = 5; Sneak Attack 6d6 of 2s = 12;
    # Searing 2 Fire, once.
    struck = strike(attacker, dummy(), [20, 3, 1, 1] + [2] * 6)
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 5, SNEAK: 12, SEARING: 2}
    assert struck.damage_dealt == 19


def test_rage_damage_and_sneak_attack_on_one_critical_hit(strike: Strike) -> None:
    # Strength rapier: 2d8 (4 + 4) + 3 = 11; Rage Damage +2 once; Sneak Attack
    # 6d6 of 1s = 6.
    struck = strike(brute(), dummy(), [20, 5, 4, 4] + [1] * 6)
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 11, RAGING: 2, SNEAK: 6}
    assert struck.damage_dealt == 19


def test_a_dexterity_rapier_takes_sneak_attack_but_not_rage_damage(
    strike: Strike,
) -> None:
    attacker = creature("Rogue", dexterity=16, weapon=RAPIER, ac=None)
    sneak(attacker)
    attacker.attach(Unseen(attacker))
    rage(attacker)
    # Dexterity 16 beats Strength 10: max(15, 2) + 6 = 21 hits; rapier 5 + 3 = 8;
    # Sneak Attack 1 + 2 + 3 = 6; no Rage Damage, which needs Strength.
    struck = strike(attacker, dummy(), [15, 2, 5, 1, 2, 3])
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 6}


def test_a_dice_rider_of_another_type_doubles_and_is_resisted_alone(
    strike: Strike,
) -> None:
    attacker, target = fighter(), dummy()
    attacker.attach(Flaming(attacker))
    target.attach(Resists(target, DamageType.FIRE))
    # Greatsword 4d6 of 1s + 4 = 8 Slashing; Flaming 2d6 (5 + 6) = 11 Fire,
    # resisted: 5. 8 + 5 = 13.
    struck = strike(attacker, target, [20, 1, 1, 1, 1, 5, 6])
    assert struck.parts_by_source == {WEAPON: 8, FLAMING: 11}
    assert struck.damage_dealt == 13


def test_a_flat_rider_of_another_type_is_not_doubled_and_is_vulnerable(
    strike: Strike,
) -> None:
    attacker, target = fighter(), dummy()
    attacker.attach(Searing(attacker))
    target.attach(Vulnerable(target, DamageType.FIRE))
    # Greatsword 4d6 of 2s + 4 = 12 Slashing; Searing 2 Fire doubled by the
    # vulnerability, not by the crit: 4. 12 + 4 = 16.
    struck = strike(attacker, target, [20, 2, 2, 2, 2])
    assert struck.parts_by_source == {WEAPON: 12, SEARING: 2}
    assert struck.damage_dealt == 16


def test_a_natural_20_hits_any_ac_and_carries_sneak_attack(strike: Strike) -> None:
    # AC 30 is out of reach of 20 + 6 = 26, but a natural 20 hits: 2d8 of 8s
    # + 3 = 19; 6d6 of 6s = 36.
    struck = strike(rogue(), dummy(ac=30), [20, 1, 8, 8] + [6] * 6)
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 55


def test_a_natural_19_misses_ac_30(strike: Strike) -> None:
    # 19 + 6 = 25 misses AC 30; nothing rolls, Sneak Attack included.
    struck = strike(rogue(), dummy(ac=30), [19, 1])
    assert struck == (Outcome.MISS, 0, {})


def test_a_critical_rage_hit_on_a_slashing_resistant_target(strike: Strike) -> None:
    target = dummy()
    target.attach(Resists(target, DamageType.SLASHING))
    # 4d6 of 3s + 3 = 15 and Rage Damage 2, all Slashing: 17 resisted to 8.
    struck = strike(barbarian(), target, [20, 3, 3, 3, 3])
    assert struck.parts_by_source == {WEAPON: 15, RAGING: 2}
    assert struck.damage_dealt == 8


def test_a_critical_hit_into_uncanny_dodge_and_rage(strike: Strike) -> None:
    target = creature("Rager", cell=1, strength=16, ac=None)
    rage(target)
    dodge(target, Policy())
    # 4d6 of 3s + 4 = 16; halved 8; resisted 4.
    struck = strike(fighter(), target, [20, 3, 3, 3, 3])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 4
    assert target.hp == 56
    assert not target.economy.can_spend(ActionCost.REACTION)


def test_a_critical_sneak_attack_into_uncanny_dodge(strike: Strike) -> None:
    target = creature("Dodger", cell=1)
    dodge(target, Policy())
    # Rapier 2d8 of 1s + 3 = 5 and Sneak Attack 6d6 of 2s = 12: 17, halved 8.
    struck = strike(rogue(), target, [20, 1, 1, 1] + [2] * 6)
    assert struck.total_damage == 17
    assert struck.damage_dealt == 8


def test_temporary_hit_points_soak_a_critical_hit_first(strike: Strike) -> None:
    target = dummy()
    target.temp_hp = 10
    # 4d6 of 6s + 4 = 28: 10 off the temporary hit points, 18 off 60.
    struck = strike(fighter(), target, [20, 6, 6, 6, 6])
    assert struck.damage_dealt == 28
    assert (target.temp_hp, target.hp) == (0, 42)


def test_a_restrained_target_gives_sneak_attack_its_advantage(strike: Strike) -> None:
    target = dummy()
    target.effects.apply(Restrained(target))
    # Advantage from the condition alone: max(20, 4) is a crit; 2d8 (2 + 3)
    # + 3 = 8; 6d6 of 1s = 6.
    struck = strike(rogue(advantage=False), target, [20, 4, 2, 3] + [1] * 6)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 6}


def test_a_poisoned_rogue_against_a_restrained_target_has_no_sneak_attack(
    strike: Strike,
) -> None:
    attacker, target = rogue(advantage=False), dummy()
    attacker.effects.apply(Poisoned(attacker))
    target.effects.apply(Restrained(target))
    # Advantage and Disadvantage cancel: one d20, a natural 20, and a crit that
    # is the rapier's alone: 2d8 (2 + 3) + 3 = 8.
    struck = strike(attacker, target, [20, 2, 3])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 8}


def test_cancelled_advantage_still_crits_on_one_d20(strike: Strike) -> None:
    attacker = rogue()
    attacker.attach(Hindered(attacker))
    # One d20, a 20: 2d8 of 1s + 3 = 5, and no Sneak Attack.
    struck = strike(attacker, dummy(), [20, 1, 1])
    assert struck.parts_by_source == {WEAPON: 5}


def test_damage_on_a_miss_takes_no_damage_roll_rider(strike: Strike) -> None:
    attacker = barbarian()
    attacker.attach(Graze(attacker))
    attacker.attach(Searing(attacker))
    # 2 + 6 = 8 misses. Graze's 3 lands; Rage Damage and Searing are
    # `on_damage_roll` riders, which a miss does not fire (`docs/decisions.md`
    # § w1f; `docs/questions.md` #44).
    struck = strike(attacker, dummy(), [2])
    assert struck == (Outcome.MISS, 3, {GRAZE: 3})


def test_damage_on_a_miss_is_resisted_by_rage(strike: Strike) -> None:
    attacker, target = fighter(), creature("Rager", cell=1, strength=16, ac=None)
    attacker.attach(Graze(attacker))
    rage(target)
    # 2 + 7 = 9 misses; Graze's 3 takes the weapon's Slashing: resisted to 1.
    struck = strike(attacker, target, [2])
    assert struck.damage_dealt == 1


def strike_unchecked(
    attacker: Creature, defender: Creature, faces: list[int]
) -> Outcome | None:
    """One attack on dice nobody checks are spent, for a clause the engine
    cannot write yet: its excess faces are not this test's failure."""
    result = resolve_attack(
        attacker, defender, rng=ScriptedRng(faces), contexts=TallyContexts()
    )
    return result.outcome


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="ROADMAP.md § The W0 debt register #40"
)
def test_a_hit_on_a_paralyzed_creature_within_5_feet_is_a_critical_hit() -> None:
    target = dummy()
    target.effects.apply(Paralyzed(target))
    # max(12, 3) + 6 = 18 hits from 5 feet: XPHB "Paralyzed" makes it a crit.
    assert strike_unchecked(rogue(advantage=False), target, [12, 3] + [1] * 8) is (
        Outcome.CRITICAL_HIT
    )


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="ROADMAP.md § The W0 debt register #40"
)
def test_a_ranged_attack_on_a_prone_creature_has_disadvantage() -> None:
    shooter = creature("Archer", dexterity=16, weapon=LONGBOW)
    target = creature("Dummy", cell=6)
    target.effects.apply(Prone(target))
    world = World()
    world.seat(shooter, "archers")
    world.seat(target, "dummies")
    # From 30 feet XPHB "Prone" gives Disadvantage: min(15, 3) + 6 = 9 misses.
    result = resolve_attack(shooter, target, rng=ScriptedRng([15, 3, 1]), world=world)
    assert result.outcome is Outcome.MISS
