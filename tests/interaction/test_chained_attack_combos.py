"""Attacks in sequence, where one leaves state the next reads: a once-per-turn
rider, one Reaction, a pool of temporary hit points, a Rage ended by dropping
to 0, death saving throws, and Advantage met by Disadvantage.

The fighter is level 5 with Strength 16, a greatsword for 2d6 + 3 slashing at
d20 + 6. The rogue is level 5 with Dexterity 16, a rapier for 1d8 + 3 piercing
at d20 + 6, Sneak Attack 3d6.
"""

from pathlib import Path

import pytest

from dndsim.conditions.paralyzed import Paralyzed
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.prone import Prone
from dndsim.conditions.stunned import Stunned
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.rules.enums import ActionCost, DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import Advantage, creature, dodger, dummy, rage, sneak
from weapon_fixtures import RAPIER

WEAPON = "engine.attack"
SNEAK = SneakAttack.ID
HIT_FOR_11 = [10, 3, 5]
"""10 + 6 = 16 hits AC 15 or less; 3 + 5 + 3 = 11 slashing."""


def rogue(*, advantage: bool = True) -> Creature:
    attacker = sneak(creature("Rogue", strength=10, dexterity=16, weapon=RAPIER))
    if advantage:
        attacker.attach(Advantage(attacker))
    return attacker


def raging(target: Creature) -> bool:
    return any(isinstance(effect, Raging) for effect in target.effects)


def test_sneak_attack_is_dodged_and_the_second_hit_is_not(strike: Strike) -> None:
    attacker, target = rogue(), dodger(dummy())
    # 8 + Sneak Attack 15 = 23, dodged: 11. The second hit on the same turn has
    # no Sneak Attack and no Reaction to meet it: 8.
    first = strike(attacker, target, [12, 12, 5, 4, 5, 6])
    second = strike(attacker, target, [12, 12, 5])
    assert first.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert first.damage_dealt == 11
    assert second.parts_by_source == {WEAPON: 8}
    assert second.damage_dealt == 8
    assert target.hp == 60 - 19


def test_the_reaction_returns_on_the_defenders_own_turn(strike: Strike) -> None:
    attacker, target = creature(), dodger(dummy())
    assert strike(attacker, target, HIT_FOR_11).damage_dealt == 5
    assert not target.economy.can_spend(ActionCost.REACTION)
    target.economy.turn_started(30)
    assert strike(attacker, target, HIT_FOR_11).damage_dealt == 5


def test_two_attackers_one_reaction(strike: Strike) -> None:
    target = dodger(dummy())
    first, second = creature("First"), creature("Second", cells=2)
    # The second stands at (2, 0), adjacent to the target at (1, 0).
    assert strike(first, target, HIT_FOR_11).damage_dealt == 5
    assert strike(second, target, HIT_FOR_11).damage_dealt == 11


def test_rage_resists_every_hit_and_the_dodge_meets_only_one(strike: Strike) -> None:
    target = dodger(creature("Raging Rogue", cells=1))
    rage(target)
    # 11 halved and resisted: 2; then 11 resisted: 5.
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 2
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 5
    assert target.hp == 60 - 7


def test_temporary_hit_points_drain_across_two_hits(strike: Strike) -> None:
    attacker, target = creature(), dummy()
    target.temp_hp = 8
    strike(attacker, target, HIT_FOR_11)
    assert (target.temp_hp, target.hp) == (0, 57)
    strike(attacker, target, HIT_FOR_11)
    assert (target.temp_hp, target.hp) == (0, 46)


def test_a_raging_hero_dropped_to_0_loses_rage_then_fails_death_saves(
    strike: Strike,
) -> None:
    attacker = creature()
    target = creature("Barbarian", max_hp=40, cells=1, player_character=True)
    rage(target)
    target.hp = 5
    # 11 resisted: 5, which leaves 0: Unconscious, so Incapacitated, so no Rage.
    assert strike(attacker, target, HIT_FOR_11).damage_dealt == 5
    assert target.hp == 0
    assert not raging(target)
    assert target.is_alive
    # Unconscious grants Advantage: max(10, 10). 11 slashing, unresisted, under
    # 40: one failed death save.
    strike(attacker, target, [10, 10, 3, 5])
    assert target.death_save_failures == 1
    # A Critical Hit is two more, and three is death.
    struck = strike(attacker, target, [20, 20, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert target.death_save_failures == 3
    assert not target.is_alive


@pytest.mark.parametrize(("raging_", "dead"), [(True, False), (False, True)])
def test_rage_resistance_is_spent_before_massive_damage_is_measured(
    raging_: bool, dead: bool
) -> None:
    target = creature("Barbarian", max_hp=20, player_character=True)
    if raging_:
        rage(target)
    target.hp = 1
    # Raging: 41 resisted is 20, 19 past the last hit point, under the 20
    # maximum: down, not dead. Unresisted, 40 past it: dead.
    resolve_damage(target, {DamageType.SLASHING: 41}, rng=ScriptedRng([]))
    assert target.hp == 0
    assert target.dead is dead


def test_a_prone_rogue_against_a_prone_target_has_no_sneak_attack(
    strike: Strike,
) -> None:
    attacker, target = rogue(advantage=False), dummy()
    attacker.effects.apply(Prone(attacker))
    target.effects.apply(Prone(target))
    # Disadvantage meets Advantage: one die, 15 + 6 = 21 hits; 5 + 3 = 8 alone.
    struck = strike(attacker, target, [15, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_two_advantages_and_one_disadvantage_still_cancel(strike: Strike) -> None:
    attacker, target = rogue(), dummy()
    attacker.effects.apply(Poisoned(attacker))
    target.effects.apply(Prone(target))
    struck = strike(attacker, target, [15, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_a_paralyzed_target_gives_sneak_attack(strike: Strike) -> None:
    attacker, target = rogue(advantage=False), dummy()
    target.effects.apply(Paralyzed(target))
    # max(5, 14) + 6 = 20 hits; 5 + 3 = 8; 3d6 = 6. Paralyzed's automatic
    # Critical Hit is declared, not written (ROADMAP.md § The W0 debt
    # register #40), so it is not asserted here.
    struck = strike(attacker, target, [5, 14, 5, 1, 2, 3])
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 6}


def test_a_stunned_rogue_cannot_dodge(strike: Strike) -> None:
    attacker, target = creature(), dodger(dummy())
    target.effects.apply(Stunned(target))
    # Stunned grants Advantage and is Incapacitated: no Reaction, 11 whole.
    struck = strike(attacker, target, [10, 10, 3, 5])
    assert struck.damage_dealt == 11


def test_no_interaction_test_draws_seeded_dice() -> None:
    seeded = "Mersenne" + "Rng"
    here = Path(__file__).parent
    assert [p.name for p in here.glob("*.py") if seeded in p.read_text()] == []
