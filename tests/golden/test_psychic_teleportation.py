"""Psychic Teleportation (XPHB 136): "As a Bonus Action, you manifest a Psychic Blade,
expend one Psionic Energy Die and roll it, and throw the blade at an unoccupied space
you can see up to a number of feet away equal to 10 times the number rolled. You then
teleport to that space, and the blade vanishes."

The Soulknife is level 9, with eight d8s, at 0; the foe is 5 feet to its east unless
told otherwise. A square is 5 feet, so a point of the die is two of them.
"""

from typing import Any

import pytest

from dndsim.actions.unarmed import Grappling
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.grappled import Grappled
from dndsim.conditions.restrained import Restrained
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY
from dndsim.features.classes.rogue.soulknife.psychic_teleportation import (
    PsychicTeleportation,
)
from dndsim.rules.enums import ActionCost
from soulknife_fixtures import dice, fight, one, soulknife, take
from weapon_fixtures import DAGGER


def field(
    foe: int = 1,
    *others: int,
    opaque: frozenset[Cell] = frozenset(),
    **kit: Any,
) -> tuple[World, Creature, Creature]:
    """A foe at `Cell(foe, 0)`, and one at `Cell(other, 0)` for each of `others`."""
    foes = [one(f"Foe {x}", cell=Cell(x, 0)) for x in (foe, *others)]
    hero = soulknife(level=9, **kit)
    return fight(PsychicTeleportation, hero=hero, foes=foes, opaque=opaque)


def throws(world: World, hero: Creature, *faces: int, **chosen: str) -> bool:
    return take(world, hero, PsychicTeleportation, faces, **chosen)


def test_30_feet_away_from_the_nearest_foe() -> None:
    world, hero, foe = field()
    assert throws(world, hero, 3)
    # 10 * 3 = 30 feet, 6 squares.
    assert hero.position == Cell(-6, 0)
    assert dice(hero) == 7
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    # It provokes nobody, spends no movement, and the blade is gone.
    assert foe.economy.can_spend(ActionCost.REACTION)
    assert hero.economy.movement_ft == 30
    assert hero.held == ()
    assert not throws(world, hero)


@pytest.mark.parametrize(
    ("roll", "feet", "ends"),
    # 80 feet allowed and 30 asked for, 6 squares; 80 asked for, 16; and a roll that
    # falls short of the 30, 10 * 1 = 10, 2 squares, for a die all the same.
    [(8, "30", -6), (8, "80", -16), (1, "30", -2)],
)
def test_as_far_as_asked_for_and_the_roll_allow(
    roll: int, feet: str, ends: int
) -> None:
    world, hero, _ = field()
    assert throws(world, hero, roll, feet=feet)
    assert hero.position == Cell(ends, 0)
    assert dice(hero) == 7


@pytest.mark.parametrize(
    ("roll", "ends"),
    # Beside the foe at 10; and 10 * 2 = 20 feet of the way, 4 squares.
    [(8, 9), (2, 4)],
)
def test_toward_a_creature_and_no_farther_than_beside_it(roll: int, ends: int) -> None:
    world, hero, _ = field(10)
    assert throws(world, hero, roll, way="toward", feet="80")
    assert hero.position == Cell(ends, 0)


def test_toward_one_on_a_diagonal() -> None:
    foe = one("Foe", cell=Cell(4, 3))
    world, hero, _ = fight(PsychicTeleportation, hero=soulknife(level=9), foes=[foe])
    throws(world, hero, 8, way="toward")
    # 15 of the 20 feet between them leave it 5 feet away.
    assert hero.position.x == 3
    assert hero.distance_to(foe) == 5


def test_past_a_creature_and_not_into_its_space() -> None:
    world, hero, _ = field(10, 1, 4)
    # 4 squares away is taken; 3 is the farthest free one.
    throws(world, hero, 2, way="toward", of="farthest of enemies", feet="80")
    assert hero.position == Cell(3, 0)


def test_with_no_space_to_throw_at_the_die_is_kept() -> None:
    world, hero, _ = field()
    # Beside the foe already: no die is rolled.
    assert throws(world, hero, way="toward")
    assert (hero.position, dice(hero)) == (Cell(0, 0), 8)
    # The Bonus Action was taken.
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


@pytest.mark.parametrize(
    ("roll", "ends"),
    # Squares 1 and 2 to the west are taken: 10 feet reach neither 3 nor 4.
    [(1, 0), (2, -4)],
)
def test_a_roll_too_low_for_the_only_space_expends_the_die(
    roll: int, ends: int
) -> None:
    world, hero, _ = field(1, -1, -2)
    assert throws(world, hero, roll, of="first of enemies")
    assert hero.position == Cell(ends, 0)
    assert dice(hero) == 7


def test_not_to_a_space_it_cannot_see() -> None:
    world, hero, _ = field(opaque=frozenset({Cell(-3, 0)}))
    throws(world, hero, 8)
    # The wall is at 3 squares, and hides what is behind it.
    assert hero.position == Cell(-2, 0)


def test_blinded_it_sees_no_space_but_what_blindsight_shows() -> None:
    world, hero, foe = field()
    hero.effects.apply(Blinded(hero, caster=foe))
    assert not throws(world, hero)
    hero.blindsight_ft = 10
    # 80 feet allowed, 10 of them seen: 2 squares.
    assert throws(world, hero, 8)
    assert hero.position == Cell(-2, 0)


def test_neither_speed_0_nor_a_foe_s_hold_stops_it() -> None:
    world, hero, foe = field()
    hero.effects.apply(Restrained(hero, caster=foe))
    assert throws(world, hero, 3)
    # 30 feet.
    assert hero.position == Cell(-6, 0)


@pytest.mark.parametrize(
    ("kit", "grapples", "could"),
    # Of two hands, the Dagger, the Shield and the creature held fill one each.
    [
        ({"weapon": DAGGER}, False, True),
        ({"weapon": DAGGER, "shield": True}, False, False),
        ({"weapon": DAGGER}, True, False),
    ],
)
def test_it_takes_a_free_hand(kit: dict[str, Any], grapples: bool, could: bool) -> None:
    world, hero, foe = field(**kit)
    if grapples:
        foe.effects.apply(Grappled(foe, caster=hero))
        hero.effects.apply(Grappling(hero, target=foe, escape_dc=10))
    assert throws(world, hero, *([3] if could else [])) is could


def test_not_without_a_die() -> None:
    world, hero, _ = field()
    hero.resources.spend(ENERGY, 8)
    assert not throws(world, hero)
