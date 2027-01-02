"""Retaliation (XPHB 54): "When you take damage from a creature that is within 5 feet
of you, you can take a Reaction to make one melee attack against that creature, using a
weapon or an Unarmed Strike."

The Barbarian is level 10 (proficiency +4) with Strength 16 (+3) and AC 15: a
greatsword at +7 for 2d6 + 3. The foe is level 5 (+3) with Strength 10, AC 15 and 60 hit
points: a longsword at +3 for 1d8. What the Barbarian strikes back with are the world's
dice.
"""

import pytest
from mastery_fixtures import FOES, HERO, at, seated

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.damage import resolve_damage
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.berserker.retaliation import Retaliation
from dndsim.rules.enums import ActionCost, DamageType
from golden_harness import Strike
from interaction_fixtures import Policy, creature
from weapon_fixtures import GREATSWORD, HALBERD, LONGBOW, LONGSWORD


def fight(
    *faces: int,
    weapon: Weapon | None = GREATSWORD,
    cell: int = 1,
    hp: int = 60,
    takes: bool = True,
) -> tuple[World, Creature, Creature, ScriptedRng]:
    """The foe's turn in round 1."""
    hero = creature("Barbarian", strength=16, level=10, weapon=weapon, hp=hp)
    foe = creature("Foe", cell=cell, weapon=LONGSWORD)
    hero.initiative, foe.initiative = HERO, FOES
    rng = ScriptedRng(faces)
    world = seated([hero], [foe], rng)
    hero.dispatcher.bind(gate=Policy(allows=takes))
    hero.attach(Retaliation(hero))
    at(world, 1, FOES)
    return world, hero, foe, rng


def test_damage_taken_is_answered_with_one_attack(strike: Strike) -> None:
    world, hero, foe, rng = fight(8, 4, 5)
    # 12 + 3 = 15 hits for 6; back, 8 + 7 = 15 hits for 4 + 5 + 3 = 12.
    strike(foe, hero, [12, 6], world=world)
    assert (hero.hp, foe.hp) == (54, 48)
    assert rng.exhausted
    assert not hero.economy.can_spend(ActionCost.REACTION)
    # One Reaction: the next 6 is not answered.
    strike(foe, hero, [12, 6], world=world)
    assert (hero.hp, foe.hp) == (48, 48)


def test_a_critical_hit_back(strike: Strike) -> None:
    world, hero, foe, _ = fight(20, 2, 2, 2, 2)
    # 4d6 of 2s + 3 = 11.
    strike(foe, hero, [12, 6], world=world)
    assert foe.hp == 60 - 11


def test_damage_that_is_no_attack_s_is_answered_too() -> None:
    _, hero, foe, _ = fight(8, 4, 5)
    # 4 + 5 + 3 = 12.
    resolve_damage(hero, {DamageType.FIRE: 5}, rng=ScriptedRng([]), attacker=foe)
    assert foe.hp == 48


def test_a_miss_declined_or_out_of_5_feet_is_not_answered(strike: Strike) -> None:
    # 11 + 3 = 14 misses.
    world, hero, foe, _ = fight()
    strike(foe, hero, [11], world=world)
    assert hero.economy.can_spend(ActionCost.REACTION)
    # Declined.
    world, hero, foe, _ = fight(takes=False)
    strike(foe, hero, [12, 6], world=world)
    assert hero.economy.can_spend(ActionCost.REACTION)
    # 5 Fire damage from 10 feet away, which the hero's Halberd reaches.
    world, hero, foe, _ = fight(weapon=HALBERD, cell=2)
    resolve_damage(hero, {DamageType.FIRE: 5}, rng=ScriptedRng([]), attacker=foe)
    assert hero.economy.can_spend(ActionCost.REACTION)
    assert (hero.hp, foe.hp) == (55, 60)


def test_damage_from_nobody_is_not_answered() -> None:
    _, hero, _, _ = fight()
    resolve_damage(hero, {DamageType.FIRE: 5}, rng=ScriptedRng([]))
    assert hero.economy.can_spend(ActionCost.REACTION)


@pytest.mark.parametrize("weapon", [LONGBOW, None], ids=["longbow", "nothing"])
def test_without_a_melee_weapon_it_is_an_unarmed_strike(
    strike: Strike, weapon: Weapon | None
) -> None:
    world, hero, foe, _ = fight(8, weapon=weapon)
    # 8 + 7 = 15 hits for 1 + 3 = 4 (XPHB "Unarmed Strike": 1 plus Strength).
    strike(foe, hero, [12, 6], world=world)
    assert foe.hp == 60 - 4


def test_a_barbarian_who_cannot_react_does_not(strike: Strike) -> None:
    # Dropped by the 6, or Incapacitated.
    world, hero, foe, _ = fight(hp=6)
    strike(foe, hero, [12, 6], world=world)
    assert (hero.hp, foe.hp) == (0, 60)
    world, hero, foe, _ = fight()
    hero.effects.apply(Incapacitated(hero))
    strike(foe, hero, [12, 6], world=world)
    assert foe.hp == 60
