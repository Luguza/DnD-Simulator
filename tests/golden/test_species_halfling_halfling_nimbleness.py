"""Halfling Nimbleness (XPHB 193): "You can move through the space of any creature that
is a size larger than you, but you can't stop in the same space."

The Halfling is Small, with a Speed of 30 feet, and walks east to a foe 20 feet off,
behind a line of creatures at 2 squares. The space of a creature that is no ally is
Difficult Terrain (XPHB, "Moving Around Other Creatures").
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.move import Move
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.species.halfling.halfling_nimbleness import HalflingNimbleness
from dndsim.rules.enums import Size
from monk_fixtures import one


def behind(size: Size, *, nimble: bool = True) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", seat=HERO, size=Size.SMALL)
    foe = fighter("Foe", cell=4)
    wall = [one(f"Wall {y}", cell=Cell(2, y), size=size) for y in range(-12, 13)]
    if nimble:
        hero.attach(HalflingNimbleness(hero))
    world = seated([hero], [foe, *wall])
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def test_through_a_medium_creature_and_out_the_other_side() -> None:
    world, hero, foe = behind(Size.MEDIUM)
    Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
    # Three squares to the side of the foe, one of them for 10 feet: 30 - 20.
    assert (hero.position.x, hero.economy.movement_ft) == (3, 10)


@pytest.mark.parametrize(("size", "nimble"), [(Size.SMALL, True), (Size.MEDIUM, False)])
def test_not_through_one_of_its_size_nor_without_it(size: Size, nimble: bool) -> None:
    world, hero, foe = behind(size, nimble=nimble)
    move = Move(hero, foe, world=world)
    if move.is_legal():
        move.execute(rng=ScriptedRng([]))
    # Short of the line.
    assert hero.position.x < 2


def test_it_does_not_stop_in_the_space() -> None:
    world, hero, foe = behind(Size.MEDIUM)
    hero.economy.turn_started(15)
    move = Move(hero, foe, world=world)
    if move.is_legal():
        move.execute(rng=ScriptedRng([]))
    # 5 feet to the line and 10 into the space are all 15: it stays short of it.
    assert hero.position.x == 1
