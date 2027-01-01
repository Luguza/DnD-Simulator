"""Who stands in an area of effect (`features/areas.py`)."""

from collections.abc import Callable

import pytest

from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.areas import in_cone, in_line, in_sphere
from dndsim.rules.enums import Size
from monk_fixtures import one

HERE = Cell(0, 0)


def _world(caster: Creature, *others: Creature, opaque: Cell | None = None) -> World:
    world = World(opaque=frozenset() if opaque is None else frozenset({opaque}))
    world.seat(caster, "heroes")
    for other in others:
        world.seat(other, "foes")
    return world


def _names(creatures: tuple[Creature, ...]) -> list[str]:
    return [each.name for each in creatures]


def test_a_sphere_holds_whoever_is_within_its_radius_of_the_square_aimed_at() -> None:
    caster = one("Caster", cell=HERE)
    at = one("At", cell=Cell(10, 0))
    edge, beyond = one("Edge", cell=Cell(14, 4)), one("Beyond", cell=Cell(15, 0))
    world = _world(caster, edge, at, beyond)
    assert _names(in_sphere(world, caster, at, 20)) == ["Edge", "At"]


def test_a_sphere_holds_its_caster_too_who_stands_in_it() -> None:
    caster, at = one("Caster", cell=HERE), one("At", cell=Cell(4, 0))
    assert _names(in_sphere(_world(caster, at), caster, at, 20)) == ["Caster", "At"]


def test_one_square_of_a_large_creature_in_the_area_is_enough() -> None:
    caster, at = one("Caster", cell=HERE), one("At", cell=Cell(10, 0))
    # Squares 5 and 6 of the row: the second is 20 feet from the centre.
    half = one("Half", cell=Cell(5, 0), size=Size.LARGE)
    out = one("Out", cell=Cell(4, 2), size=Size.LARGE)
    assert _names(in_sphere(_world(caster, at, half, out), caster, at, 20)) == [
        "At",
        "Half",
    ]


def test_a_sphere_is_centred_on_the_nearest_square_of_a_big_creature() -> None:
    caster, at = one("Caster", cell=HERE), one("At", cell=Cell(6, 0), size=Size.HUGE)
    near, far = one("Near", cell=Cell(2, 0)), one("Far", cell=Cell(11, 0))
    assert _names(in_sphere(_world(caster, at, near, far), caster, at, 20)) == [
        "At",
        "Near",
    ]


@pytest.mark.parametrize("area", [in_cone, in_line])
def test_a_cone_and_a_line_leave_their_caster_out(
    area: Callable[[World, Creature, Creature, int], tuple[Creature, ...]],
) -> None:
    caster = one("Caster", cell=HERE, size=Size.LARGE)
    at, far = one("At", cell=Cell(2, 0)), one("Far", cell=Cell(5, 0))
    world = _world(caster, at, far)
    # From the square (1, 0), 15 feet reach (4, 0).
    assert _names(area(world, caster, at, 15)) == ["At"]


def test_a_cone_widens_and_a_line_does_not() -> None:
    caster, at = one("Caster", cell=HERE), one("At", cell=Cell(3, 0))
    beside = one("Beside", cell=Cell(3, 1))
    world = _world(caster, at, beside)
    assert _names(in_cone(world, caster, at, 15)) == ["At", "Beside"]
    assert _names(in_line(world, caster, at, 15)) == ["At"]


def test_the_dead_are_in_no_area_and_the_unconscious_are() -> None:
    caster, at = one("Caster", cell=HERE), one("At", cell=Cell(8, 0))
    down, dead = one("Down", cell=Cell(8, 1)), one("Dead", cell=Cell(8, 2))
    world = _world(caster, at, down, dead)
    down.hp = 0
    dead.die()
    assert _names(in_sphere(world, caster, at, 20)) == ["At", "Down"]


def test_a_wall_keeps_an_area_from_who_is_behind_it() -> None:
    caster, at = one("Caster", cell=HERE), one("At", cell=Cell(1, 0))
    behind = one("Behind", cell=Cell(3, 0))
    world = _world(caster, at, behind, opaque=Cell(2, 0))
    assert _names(in_line(world, caster, at, 30)) == ["At"]
    assert _names(in_sphere(world, caster, at, 20)) == ["Caster", "At"]
