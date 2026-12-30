"""Psionic Strike (XPHB 98): "Once on each of your turns, immediately after you hit a
target within 30 feet of yourself with an attack and deal damage to it with a weapon,
you can expend one Psionic Energy Die, rolling it and dealing Force damage to the
target equal to the number rolled plus your Intelligence modifier."

The Psi Warrior is level 5: +6 with a longsword against AC 15, so an 8 misses and a 9
hits, for 1d8 + 3, and six d8s, each + 3 as Force damage. The Force die is on the
world's script, the attack's on `strike`'s.
"""

import pytest
from mastery_fixtures import FOES, HERO, at
from psi_fixtures import bind, dice, one, psi, seated

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.world import World
from dndsim.features.classes.fighter.psi_warrior.psionic_power import (
    ENERGY,
    PsionicPower,
)
from dndsim.features.classes.fighter.psi_warrior.psionic_strike import PsionicStrike
from dndsim.rules.enums import DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import Graze, Immune
from weapon_fixtures import HAND_CROSSBOW, LONGSWORD


def fight(
    *force: int,
    cell: int = 1,
    hp: int = 60,
    intelligence: int = 16,
    weapon: Weapon = LONGSWORD,
    declines: bool = False,
    powered: bool = True,
) -> tuple[World, Creature, Creature]:
    """The Psi Warrior on its turn, and the foe; `force` are the faces of the
    Psionic Energy Dice."""
    hero = psi(intelligence=intelligence, weapon=weapon)
    foe = one("Foe", cell=cell, hp=hp)
    world = seated([hero], [foe], ScriptedRng(force))
    features = (PsionicPower, PsionicStrike) if powered else (PsionicStrike,)
    entries = [] if declines else [Entry(PsionicStrike.ID)]
    bind(hero, world, *features, entries=entries)
    return world, hero, foe


def test_a_hit_is_followed_by_the_die_and_intelligence(strike: Strike) -> None:
    _, hero, foe = fight(4)
    # 5 + 3 = 8 Slashing, then 4 + 3 = 7 Force of its own: 60 - 15 = 45.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert foe.hp == 45
    assert dice(hero) == 5


def test_the_damage_is_force(strike: Strike) -> None:
    _, hero, foe = fight(4)
    foe.attach(Immune(foe, DamageType.FORCE))
    strike(hero, foe, [9, 5])
    # 5 + 3 = 8, and none of the 7; the die is expended.
    assert (foe.hp, dice(hero)) == (52, 5)


def test_a_critical_hit_does_not_double_the_die(strike: Strike) -> None:
    _, hero, foe = fight(4)
    # 5 + 6 + 3 = 14, and 4 + 3 = 7: 60 - 21 = 39.
    assert strike(hero, foe, [20, 5, 6]).damage_dealt == 14
    assert foe.hp == 39


def test_once_on_each_of_its_turns(strike: Strike) -> None:
    world, hero, foe = fight(4, 8)
    strike(hero, foe, [9, 5])
    strike(hero, foe, [9, 5])
    # 8 + 7, and 8: 60 - 23 = 37.
    assert (foe.hp, dice(hero)) == (37, 5)
    at(world, 2, HERO)
    # 8 and 8 + 3 = 11: 37 - 19 = 18.
    strike(hero, foe, [9, 5])
    assert (foe.hp, dice(hero)) == (18, 4)


def test_a_miss_does_not_use_up_the_turn_s(strike: Strike) -> None:
    _, hero, foe = fight(1)
    # 8 + 6 = 14 misses.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    assert (foe.hp, dice(hero)) == (60, 6)
    # 5 + 3 = 8 and 1 + 3 = 4: 60 - 12 = 48.
    strike(hero, foe, [9, 5])
    assert foe.hp == 48


def test_not_after_the_damage_of_a_miss(strike: Strike) -> None:
    _, hero, foe = fight()
    hero.attach(Graze(hero))
    # 14 misses, for a flat 3 all the same.
    strike(hero, foe, [8])
    assert (foe.hp, dice(hero)) == (57, 6)


def test_not_on_another_s_turn(strike: Strike) -> None:
    world, hero, foe = fight()
    at(world, 1, FOES)
    # An Opportunity Attack: 5 + 3 = 8, whole.
    strike(hero, foe, [9, 5], opportunity=True)
    assert (foe.hp, dice(hero)) == (52, 6)


def test_not_when_the_hit_dealt_no_damage(strike: Strike) -> None:
    _, hero, foe = fight()
    foe.attach(Immune(foe, DamageType.SLASHING))
    # None of the 5 + 3, so all six dice are left.
    strike(hero, foe, [9, 5])
    assert (foe.hp, dice(hero)) == (60, 6)


def test_not_with_an_unarmed_strike(strike: Strike) -> None:
    _, hero, foe = fight()
    # 1 + 3 = 4 Bludgeoning, by no weapon.
    strike(hero, foe, [9], weapon=UNARMED_STRIKE)
    assert (foe.hp, dice(hero)) == (56, 6)


@pytest.mark.parametrize(
    ("cell", "faces", "force", "hp"),
    [
        # 6 squares are 30 feet: 4 and 2 + 3 = 5, 60 - 9 = 51.
        (6, [12, 4], (2,), 51),
        # 7 are 35, past the bow's normal range too, so two d20s: 60 - 4 = 56.
        (7, [12, 12, 4], (), 56),
    ],
)
def test_within_30_feet(
    strike: Strike, cell: int, faces: list[int], force: tuple[int, ...], hp: int
) -> None:
    # Dexterity 10 and proficiency +3: 12 + 3 = 15 hits, for 1d6.
    world, hero, foe = fight(*force, cell=cell, weapon=HAND_CROSSBOW)
    assert strike(hero, foe, faces, world=world).damage_dealt == 4
    assert foe.hp == hp


def test_no_die_goes_to_the_dead(strike: Strike) -> None:
    _, hero, foe = fight(hp=8)
    # 5 + 3 = 8, all it has.
    strike(hero, foe, [9, 5])
    assert foe.dead
    assert dice(hero) == 6


def test_not_without_a_die_nor_when_not_wanted(strike: Strike) -> None:
    spent = fight()
    spent[1].resources.spend(ENERGY, 6)
    for _, hero, foe in (spent, fight(declines=True), fight(powered=False)):
        # 5 + 3 = 8 and no more.
        strike(hero, foe, [9, 5])
        assert foe.hp == 52


def test_a_negative_modifier_can_leave_nothing(strike: Strike) -> None:
    _, hero, foe = fight(1, intelligence=6)
    # 1 - 2 is less than 0: 60 - 8 = 52, and the die is expended.
    strike(hero, foe, [9, 5])
    assert (foe.hp, dice(hero)) == (52, 5)
