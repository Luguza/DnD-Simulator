"""Moving a creature that does not walk: a push, a pull, a teleport.

None of them provokes an Opportunity Attack or spends movement (XPHB,
"Combat" -> Opportunity Attacks). `docs/decisions.md` § w2j, § w3t.
"""

import math
from typing import Final

from dndsim.core.geometry import Cell, distance_ft, footprint
from dndsim.creatures.creature import Creature
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.world import World
from dndsim.hooks.contexts import Combatant
from dndsim.rules.constants import CELL_SIZE_FT, SIZE_WIDTH_CELLS
from dndsim.rules.enums import Size

__all__ = ["compass_step", "pull", "push", "square_beyond", "teleport"]

_TAN_22_5: Final = math.sqrt(2) - 1
"""Where the nearest compass direction turns from straight to diagonal."""


def square_beyond(world: World, origin: Combatant, target: Creature) -> Cell | None:
    """The anchor 5 feet directly away from `origin` that `target` would be
    pushed to, or `None` when a creature stands in the way."""
    dx, dy = _direction(origin, target)
    square = Cell(target.position.x + dx, target.position.y + dy)
    return square if _clear(world, target, square) else None


def push(world: World, target: Creature, origin: Combatant, distance_ft: int) -> None:
    """Move `target` up to `distance_ft` directly away from `origin`, stopping
    short of the first square a creature stands in."""
    dx, dy = _direction(origin, target)
    if (dx, dy) == (0, 0):
        return
    for _ in range(distance_ft // CELL_SIZE_FT):
        square = Cell(target.position.x + dx, target.position.y + dy)
        if not _clear(world, target, square):
            return
        _place(world, target, square)
        if target.position != square:
            # Whoever's radius it entered moved it on.
            return


def pull(world: World, target: Creature, origin: Combatant, distance_ft: int) -> None:
    """Move `target` up to `distance_ft` directly toward `origin`, stopping
    where another step would not bring it nearer or a creature stands."""
    for _ in range(distance_ft // CELL_SIZE_FT):
        dx, dy = _direction(origin, target)
        square = Cell(target.position.x - dx, target.position.y - dy)
        if _gap(square, target, origin) >= _gap(target.position, target, origin):
            return
        if not _clear(world, target, square):
            return
        _place(world, target, square)
        if target.position != square:
            # Whoever's radius it entered moved it on.
            return


def teleport(world: World, target: Creature, square: Cell) -> None:
    """Put `target` on `square`; it stays where it is when a creature stands
    there."""
    if _clear(world, target, square):
        _place(world, target, square)


def _place(world: World, target: Creature, square: Cell) -> None:
    walk_provoking(target, (square,), world, provokes=False, charge=False)


def _gap(square: Cell, target: Creature, origin: Combatant) -> int:
    """Feet between `origin` and `target`, were `target` on `square`."""
    return distance_ft(
        square,
        Cell(origin.position.x, origin.position.y),
        origin_size=target.size,
        destination_size=origin.size,
    )


def _direction(origin: Combatant, target: Creature) -> tuple[int, int]:
    position = origin.position
    return compass_step(
        Cell(position.x, position.y), origin.size, target.position, target.size
    )


def compass_step(
    origin: Cell, origin_size: Size, target: Cell, target_size: Size
) -> tuple[int, int]:
    """The step along the compass direction, of the eight, nearest the line
    from the centre of one footprint, anchored at `origin`, to the other's."""
    width = SIZE_WIDTH_CELLS[origin_size]
    target_width = SIZE_WIDTH_CELLS[target_size]
    # Twice each centre, so a footprint of even width stays on integers.
    dx = (2 * target.x + target_width) - (2 * origin.x + width)
    dy = (2 * target.y + target_width) - (2 * origin.y + width)
    return _step(dx, dy), _step(dy, dx)


def _step(along: int, across: int) -> int:
    """The step on one axis of the compass direction, of the eight, nearest
    the line between two centres `along` and `across` apart on the two axes."""
    if abs(along) < _TAN_22_5 * abs(across):
        return 0
    return (along > 0) - (along < 0)


def _clear(world: World, target: Creature, square: Cell) -> bool:
    """Whether `target` would share no square with another living creature."""
    cells = footprint(square, target.size)
    for creature in world:
        if creature is target or creature.dead:
            continue
        if SIZE_WIDTH_CELLS[creature.size] == 1:
            if creature.position in cells:
                return False
        elif any(cell in cells for cell in footprint(creature.position, creature.size)):
            return False
    return True
