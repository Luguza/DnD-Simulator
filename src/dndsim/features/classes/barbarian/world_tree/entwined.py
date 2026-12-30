"""Where Branches of the Tree brings its target, and what holds it there (XPHB 56)."""

from typing import ClassVar

from dndsim.core.geometry import Cell, clearance, distance_ft, footprint
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import Combatant

__all__ = ["Entwined", "space_beside"]


class Entwined(Effect):
    """Speed 0."""

    __slots__ = ()

    ID = "barbarian.world_tree.entwined"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 56",
        "After the target teleports, you can reduce its Speed to 0 until the end of "
        "the current turn.",
    )
    SPEED_ZERO = True


def space_beside(me: Creature, target: Combatant) -> Cell:
    """The unoccupied space nearest to `me`, and of those as near the one nearest to
    `target`, whose own space is occupied."""
    here, there = me.position, Cell(target.position.x, target.position.y)
    filled = {
        square
        for one in (me, *me.within(60))
        for square in footprint(Cell(one.position.x, one.position.y), one.size)
    }
    free = clearance(target.size, filled)
    around = range(-10, 11)
    spaces = (Cell(here.x + x, here.y + y) for x in around for y in around)

    def far(space: Cell) -> tuple[int, int]:
        size = target.size
        mine = distance_ft(here, space, origin_size=me.size, destination_size=size)
        return mine, distance_ft(there, space)

    return min(filter(free, spaces), key=far)
