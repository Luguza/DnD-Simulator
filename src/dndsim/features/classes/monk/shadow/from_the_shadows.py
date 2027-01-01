"""What Shadow Step leaves, and where it goes (XPHB 105)."""

from typing import ClassVar

from dndsim.core.geometry import (
    Cell,
    clearance,
    distance_ft,
    footprint,
    has_line_of_sight,
)
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.engine.world import World
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition

__all__ = ["FromTheShadows", "space_by"]


class FromTheShadows(Effect):
    """Advantage on its owner's next melee attack this turn."""

    __slots__ = ()

    ID = "monk.shadow.from_the_shadows"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 105",
        "You then have Advantage on the next melee attack you make before the end of "
        "the current turn.",
    )

    def __init__(self, owner: Creature) -> None:
        rest = Duration.until_end_of_current_turn()
        super().__init__(owner, duration=rest, charges=1)

    @hook("on_declare_attack")
    def strike(self, ctx: AttackDeclaredContext) -> R:
        """Gives it, and is used up whether or not the attack hits."""
        if ctx.ranged:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        self.consume()
        return R.APPLIED


def space_by(world: World, me: Creature, other: Creature) -> Cell | None:
    """The unoccupied space within 5 feet of `other` that is nearest to `me`, another
    than its own, which it sees within 60 feet; `None` when there is none."""
    here, there, opaque = me.position, other.position, world.opaque
    filled = set(opaque)
    for one in world:
        if one is not me and not one.dead:
            filled.update(footprint(one.position, one.size))
    free = clearance(me.size, filled)
    sight = _sight_ft(me)
    # No creature is wider than 4 squares.
    around = range(-5, 6)
    found = [
        space
        for space in (Cell(there.x + x, there.y + y) for x in around for y in around)
        if space != here
        and free(space)
        and distance_ft(here, space) <= sight
        and distance_ft(space, there, origin_size=me.size, destination_size=other.size)
        <= 5
        and has_line_of_sight(here, space, opaque=opaque)
    ]
    return min(found, key=lambda space: distance_ft(here, space), default=None)


def _sight_ft(me: Creature) -> int:
    if not me.has_condition(Condition.BLINDED):
        return 60
    senses = [me.blindsight_ft, *(e.blindsight_ft for e in me.effects.active)]
    return min(60, max(senses))
