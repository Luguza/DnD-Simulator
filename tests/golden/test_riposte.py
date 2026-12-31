"""Riposte (XPHB 95, 93): "When a creature misses you with a melee attack roll, you can
take a Reaction and expend one Superiority Die to make a melee attack roll with a weapon
or an Unarmed Strike against the creature. If you hit, add the Superiority Die to the
attack's damage. [...] You can use only one maneuver per attack."

The Battle Master has AC 15, Strength 16 and four d8s: a longsword at +6 for 1d8 + 3.
The foe is level 5 (+3) with AC 15 and 60 hit points: a longsword at +3, so an 11 misses
and a 12 hits. What the Battle Master strikes back with are the world's dice.
"""

from collections.abc import Iterable

import pytest
from battle_master_fixtures import battle_master, dice, fight, one
from mastery_fixtures import FOES, HERO, LATER, at

from dndsim.actions.attack import Attack
from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.aimed_die import AimedDie
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    SUPERIORITY,
)
from dndsim.features.classes.fighter.battle_master.riposte import Riposte
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.rules.enums import ActionCost, Condition, Outcome
from golden_harness import Strike
from weapon_fixtures import HALBERD, HANDAXE, LONGBOW, LONGSWORD


def riposting(
    *rolls: int,
    features: tuple[type[Feature], ...] = (Riposte,),
    weapon: Weapon | None = LONGSWORD,
    foe_weapon: Weapon = LONGSWORD,
    cell: int = 1,
    entries: Iterable[Entry] | None = None,
) -> tuple[World, Creature, Creature]:
    """The foe's turn in round 1."""
    world, hero, foe = fight(
        *features,
        rolls=rolls,
        hero=battle_master(weapon=weapon),
        foes=[one("Foe", cell=cell, weapon=foe_weapon)],
        entries=entries,
    )
    at(world, 1, FOES)
    return world, hero, foe


def test_a_miss_is_answered_with_an_attack_and_the_die(strike: Strike) -> None:
    world, hero, foe = riposting(9, 5, 4)
    # 11 + 3 = 14 misses. Back, 9 + 6 = 15 hits for 5 + 3 + 4 = 12.
    assert strike(foe, hero, [11], world=world).outcome is Outcome.MISS
    assert foe.hp == 48
    assert dice(hero) == 3
    assert not hero.economy.can_spend(ActionCost.REACTION)
    # One Reaction: the next miss is not answered, and the die is for one attack.
    strike(foe, hero, [11], world=world)
    assert (foe.hp, dice(hero)) == (48, 3)
    assert strike(hero, foe, [9, 5], world=world).damage_dealt == 8


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    world, hero, foe = riposting(20, 1, 2, 4, 6)
    strike(foe, hero, [11], world=world)
    # 1 + 2 + 3 = 6, and 4 + 6 = 10.
    assert foe.hp == 44


def test_the_die_is_spent_on_a_riposte_that_misses(strike: Strike) -> None:
    world, hero, foe = riposting(8)
    strike(foe, hero, [11], world=world)
    assert (foe.hp, dice(hero)) == (60, 3)
    # And over with it: 5 + 3 = 8.
    assert strike(hero, foe, [9, 5], world=world).damage_dealt == 8


def test_the_die_of_a_riposte_that_was_prevented_goes_on_no_other_attack() -> None:
    world, hero, foe = riposting()
    at(world, 1, HERO)
    hero.effects.apply(AimedDie(hero, foe))
    # 9 + 6 = 15 hits for 5 + 3 = 8, of the Attack action and with no die to roll.
    struck = Attack(hero, foe, world=world).execute(rng=ScriptedRng([9, 5]))
    assert struck.damage_dealt == 8
    assert foe.hp == 52


def test_a_hit_is_not_answered(strike: Strike) -> None:
    # 12 + 3 = 15 hits: all four dice are left.
    world, hero, foe = riposting()
    strike(foe, hero, [12, 4], world=world)
    assert dice(hero) == 4


def test_nor_a_miss_with_a_ranged_attack(strike: Strike) -> None:
    # Beside the archer, who has Disadvantage.
    world, hero, foe = riposting(foe_weapon=LONGBOW)
    strike(foe, hero, [2, 3], world=world)
    assert dice(hero) == 4
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_nor_a_miss_against_an_ally(strike: Strike) -> None:
    # 11 + 3 = 14 misses the ally: all four dice are left.
    world, hero, foe = riposting()
    ally = one("Ally", seat=LATER)
    world.seat(ally, "heroes")
    strike(foe, ally, [11], world=world)
    assert dice(hero) == 4


def test_nothing_is_spent_out_of_reach(strike: Strike) -> None:
    # A halberd misses from 10 feet. A handaxe would have to be thrown.
    world, hero, foe = riposting(weapon=HANDAXE, foe_weapon=HALBERD, cell=2)
    strike(foe, hero, [2, 3], world=world)
    assert (foe.hp, dice(hero)) == (60, 4)
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_from_10_feet_with_a_weapon_that_reaches(strike: Strike) -> None:
    world, hero, foe = riposting(9, 5, 4, weapon=HALBERD, foe_weapon=HALBERD, cell=2)
    strike(foe, hero, [2, 3], world=world)
    # 5 + 3 + 4 = 12.
    assert foe.hp == 48


@pytest.mark.parametrize("weapon", [None, LONGBOW])
def test_with_no_melee_weapon_an_unarmed_strike(
    strike: Strike, weapon: Weapon | None
) -> None:
    world, hero, foe = riposting(9, 4, weapon=weapon)
    strike(foe, hero, [11], world=world)
    # 1 + 3 + 4 = 8.
    assert foe.hp == 52


def test_it_is_the_attack_s_one_maneuver(strike: Strike) -> None:
    world, hero, foe = riposting(9, 5, 4, features=(TripAttack, Riposte))
    strike(foe, hero, [11], world=world)
    # 5 + 3 + 4 = 12, with one die, and no save against falling.
    assert foe.hp == 48
    assert dice(hero) == 3
    assert not foe.has_condition(Condition.PRONE)


def test_not_without_a_die(strike: Strike) -> None:
    world, hero, foe = riposting()
    hero.resources.spend(SUPERIORITY, 4)
    strike(foe, hero, [11], world=world)
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_not_when_the_policy_declines(strike: Strike) -> None:
    # 11 + 3 = 14 misses: 60 hit points and all four dice are left.
    world, hero, foe = riposting(entries=[])
    strike(foe, hero, [11], world=world)
    assert (foe.hp, dice(hero)) == (60, 4)
