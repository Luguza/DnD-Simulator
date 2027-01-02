"""Who can switch places with whom (XPHB 94, "Bait and Switch")."""

from dndsim.core.geometry import Cell, distance_ft, footprint
from dndsim.creatures.creature import Creature
from dndsim.engine.query import allies_of
from dndsim.engine.world import World

__all__ = ["feet_to_switch", "partners"]


def feet_to_switch(creature: Creature) -> int:
    """The movement `creature` spends: 5 feet, each of which costs an extra foot to
    one that crawls."""
    return 10 if any(held.CRAWLS for held in creature.effects.active) else 5


def partners(creature: Creature, world: World) -> list[Creature]:
    """The allies `creature` can switch places with now: an ally is willing, and
    nobody else."""
    if not creature.pace_ft or not creature.economy.can_move(feet_to_switch(creature)):
        return []
    return [
        one
        for one in allies_of(world, creature)
        if creature.distance_to(one) <= 5
        and not one.incapacitated
        and _fit(creature, one, world)
        and _dares(creature, one.position)
        and _dares(one, creature.position)
    ]


def _fit(one: Creature, other: Creature, world: World) -> bool:
    """Whether each fits where the other stands, which two of one size do."""
    if one.size is other.size:
        return True
    ones = {*footprint(other.position, one.size)}
    others = {*footprint(one.position, other.size)}
    taken = {
        cell
        for each in world
        if each not in (one, other) and not each.dead
        for cell in footprint(each.position, each.size)
    }
    return ones.isdisjoint(others) and taken.isdisjoint(ones | others)


def _dares(creature: Creature, square: Cell) -> bool:
    """Whether `creature` may willingly go to `square`: one afraid goes no closer
    to what it fears."""
    feared = (held.caster for held in creature.effects.active if held.NO_APPROACH)
    return all(
        one is None
        or creature.distance_to(one)
        <= distance_ft(
            square,
            Cell(one.position.x, one.position.y),
            origin_size=creature.size,
            destination_size=one.size,
        )
        for one in feared
    )
