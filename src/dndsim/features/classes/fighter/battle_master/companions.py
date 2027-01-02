"""Whom a maneuver that asks for a companion may be for (XPHB 94, 95)."""

from dndsim.creatures.creature import Creature
from dndsim.engine.query import allies_of
from dndsim.engine.world import World
from dndsim.rules.enums import Condition

__all__ = ["companions"]


def companions(creature: Creature, world: World) -> list[Creature]:
    """The allies of `creature` that can see or hear it, in seating order. One that
    is Unconscious does neither: it is "unaware of its surroundings"."""
    return [
        one
        for one in allies_of(world, creature)
        if not one.has_condition(Condition.UNCONSCIOUS)
        and (one.can_see(creature) or not one.has_condition(Condition.DEAFENED))
    ]
