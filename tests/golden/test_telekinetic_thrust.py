"""Telekinetic Thrust (XPHB 99): "When you deal damage to a target with your Psionic
Strike, you can force the target to make a Strength saving throw (DC 8 plus your
Intelligence modifier and Proficiency Bonus). On a failed save, you can give the
target the Prone condition or transport it up to 10 feet horizontally."

The Psi Warrior is level 7 with Intelligence 16: DC 8 + 3 + 3 = 14, and the foe's save
is the d20 alone. It has a longsword at +6 against AC 15, for 1d8 + 3, and Psionic
Strike (XPHB 98), 1d8 + 3 Force. The world's script is the Force die, then the save.
"""

import pytest
from mastery_fixtures import HERO, at
from psi_fixtures import bind, dice, one, psi, seated

from dndsim.apl.apl import Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.psi_warrior.psionic_power import (
    ENERGY,
    PsionicPower,
)
from dndsim.features.classes.fighter.psi_warrior.psionic_strike import PsionicStrike
from dndsim.features.classes.fighter.psi_warrior.telekinetic_thrust import (
    TelekineticThrust,
)
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Condition, DamageType
from golden_harness import Strike
from interaction_fixtures import Immune, Reduces
from weapon_fixtures import DAGGER

FEATURES: tuple[type[Feature], ...] = (PsionicPower, PsionicStrike, TelekineticThrust)


def fight(
    *rolls: int, cell: int = 1, declines: bool = False, hp: int = 60, **chosen: str
) -> tuple[World, Creature, Creature]:
    """The Psi Warrior on its turn, and the foe."""
    hero, foe = psi(level=7), one("Foe", cell=cell, hp=hp)
    world = seated([hero], [foe], ScriptedRng(rolls))
    entries = [Entry(PsionicStrike.ID)]
    if not declines:
        entries.append(Entry(TelekineticThrust.ID, with_=tuple(chosen.items())))
    bind(hero, world, *FEATURES, entries=entries)
    return world, hero, foe


def prone(foe: Creature) -> bool:
    return foe.has_condition(Condition.PRONE)


@pytest.mark.parametrize(("d20", "falls"), [(13, True), (14, False)])
def test_a_strength_save_against_14_or_prone(
    strike: Strike, d20: int, falls: bool
) -> None:
    _, hero, foe = fight(4, d20)
    # 5 + 3 = 8 and 4 + 3 = 7: 60 - 15 = 45. One die, the Psionic Strike's.
    strike(hero, foe, [9, 5])
    assert (foe.hp, prone(foe), dice(hero)) == (45, falls, 5)


def test_a_strong_foe_adds_its_modifier(strike: Strike) -> None:
    world, hero, _ = fight(4, 11)
    brute = one("Brute", cell=1, strength=16)
    world.seat(brute, "foes")
    # 11 + 3 = 14 meets the DC.
    strike(hero, brute, [9, 5])
    assert not prone(brute)


@pytest.mark.parametrize(
    ("way", "feet", "cell", "ends"),
    [
        # From 5 feet, 10 farther; or 5, as asked; and 10 when asked for 20.
        ("away", "10", 1, 3),
        ("away", "5", 1, 2),
        ("away", "20", 1, 3),
        # From 20 feet, 10 nearer.
        ("toward", "10", 4, 2),
    ],
)
def test_or_moved_up_to_10_feet(
    strike: Strike, way: str, feet: str, cell: int, ends: int
) -> None:
    world, hero, foe = fight(4, 13, cell=cell, thrust=way, feet=feet)
    # A dagger, swung or thrown up to 20 feet: a 9 hits, for 2 + 3.
    strike(hero, foe, [9, 2], weapon=DAGGER, world=world)
    assert foe.position == Cell(ends, 0)
    assert not prone(foe)


def test_a_save_made_leaves_it_where_it_stood(strike: Strike) -> None:
    _, hero, foe = fight(4, 14, thrust="away")
    strike(hero, foe, [9, 5])
    assert foe.position == Cell(1, 0)


def test_no_save_unless_the_strike_dealt_damage(strike: Strike) -> None:
    # The Force die alone is on the script: a save rolled would fail the test.
    _, hero, foe = fight(4)
    foe.attach(Immune(foe, DamageType.FORCE))
    # 5 + 3 = 8, and 0.
    strike(hero, foe, [9, 5])
    assert (foe.hp, prone(foe), dice(hero)) == (52, False, 5)
    _, hero, foe = fight(1)
    foe.attach(Reduces(foe, 4))
    # 5 + 3 - 4 = 4, and 1 + 3 - 4 = 0: 60 - 4 = 56.
    strike(hero, foe, [9, 5])
    assert (foe.hp, prone(foe)) == (56, False)


def test_temporary_hit_points_are_damage_dealt(strike: Strike) -> None:
    _, hero, foe = fight(4, 13)
    foe.temp_hp = 20
    # 8 and 7 off the 20 leave 5.
    strike(hero, foe, [9, 5])
    assert (foe.hp, foe.temp_hp, prone(foe)) == (60, 5, True)


def test_no_save_without_a_strike(strike: Strike) -> None:
    world, hero, foe = fight(4, 14, 4, 13)
    # The first attack's Strike, saved against, is the turn's: the second has none.
    strike(hero, foe, [9, 5])
    strike(hero, foe, [9, 5])
    assert not prone(foe)
    at(world, 2, HERO)
    # And the next turn's: 13 fails.
    strike(hero, foe, [9, 5])
    assert prone(foe)
    # No die, no Strike.
    _, hero, foe = fight()
    hero.resources.spend(ENERGY, 6)
    strike(hero, foe, [9, 5])
    assert not prone(foe)


def test_not_when_not_wanted_nor_of_the_dead(strike: Strike) -> None:
    _, hero, foe = fight(4, declines=True)
    strike(hero, foe, [9, 5])
    assert (foe.hp, prone(foe)) == (45, False)
    # 8, and 7 of the 5 left.
    _, hero, foe = fight(4, hp=13)
    strike(hero, foe, [9, 5])
    assert foe.dead


def test_the_profile() -> None:
    hero = psi(level=7)
    # 8 + 3 + 3 = 14.
    assert TelekineticThrust.DEBUFF_PROFILE is not None
    assert TelekineticThrust.DEBUFF_PROFILE.of(TelekineticThrust(hero)) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
        save=Save(Ability.STRENGTH, 14),
    )
