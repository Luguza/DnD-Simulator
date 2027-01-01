"""Who stands in an area of effect: the creatures in a Sphere, a Cone or a Line
that a policy aimed at one creature (`docs/decisions.md` § w4f2).

A creature is in an area that covers any square of its footprint. Sources: XPHB
Rules Glossary "Area of Effect", "Sphere", "Cone", "Line".
"""

from collections.abc import Iterable
from itertools import product

from dndsim.core.geometry import Cell, cone, footprint, line, sphere
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World

__all__ = ["in_cone", "in_line", "in_sphere"]


def in_sphere(
    world: World, caster: Creature, at: Creature, radius_ft: int
) -> tuple[Creature, ...]:
    """Every living creature in the Sphere centred on the square of `at` nearest to
    `caster`, in seating order; `caster` too, if it stands in it. Whether that
    square is within range and in sight is the caller's to ask."""
    _, centre = _aim(caster, at)
    return _standing_in(world, sphere(centre, radius_ft, opaque=world.opaque))


def in_cone(
    world: World, caster: Creature, at: Creature, length_ft: int
) -> tuple[Creature, ...]:
    """Every other living creature in the Cone that `caster` makes toward `at`, in
    seating order. It takes the nearest of eight directions, so it may miss `at`."""
    origin, toward = _aim(caster, at)
    cells = cone(origin, toward, length_ft, opaque=world.opaque)
    return tuple(one for one in _standing_in(world, cells) if one is not caster)


def in_line(
    world: World, caster: Creature, at: Creature, length_ft: int
) -> tuple[Creature, ...]:
    """`in_cone()` for a Line 5 feet wide."""
    origin, toward = _aim(caster, at)
    cells = line(origin, toward, length_ft, opaque=world.opaque)
    return tuple(one for one in _standing_in(world, cells) if one is not caster)


def _aim(caster: Creature, at: Creature) -> tuple[Cell, Cell]:
    """The square of each that is nearest to the other, as the crow flies."""

    def apart(pair: tuple[Cell, Cell]) -> int:
        one, other = pair
        return (one.x - other.x) ** 2 + (one.y - other.y) ** 2

    squares = product(
        footprint(caster.position, caster.size), footprint(at.position, at.size)
    )
    return min(squares, key=apart)


def _standing_in(world: World, cells: Iterable[Cell]) -> tuple[Creature, ...]:
    covered = frozenset(cells)
    return tuple(
        one
        for one in world
        if not one.dead and not covered.isdisjoint(footprint(one.position, one.size))
    )
