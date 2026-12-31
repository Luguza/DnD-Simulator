"""`ThrownStep`, the Bonus Action of Psychic Teleportation (XPHB 136)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell, distance_ft, footprint, has_line_of_sight
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.follow_ups import resolve_follow_up
from dndsim.engine.forced_movement import compass_step
from dndsim.engine.world import World
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY
from dndsim.hooks.contexts import Combatant, Teleport
from dndsim.rules.constants import CELL_SIZE_FT
from dndsim.rules.enums import ActionCost, Condition

__all__ = ["ThrownStep"]


class ThrownStep(Action[None]):
    """Expends a die and teleports the actor up to 10 feet for each point of it,
    past any creature in between.

    With no space to throw at even on the die's highest face, no die is
    expended; when only the roll falls short, it is, and the actor lands as near
    the space as the roll allows, or stays where it is when nothing nearer is free.
    """

    __slots__ = ("die", "world")

    ID: ClassVar[str] = "rogue.soulknife.psychic_teleportation"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, world: World, die: Dice) -> None:
        super().__init__(actor)
        self.world = world
        self.die = die

    def _permits(self) -> bool:
        me = self.actor
        return me.resources.can_spend(ENERGY) and me.free_hands > 0 and self._sees() > 0

    def _sees(self) -> int:
        """How far off it sees a space, as far as any roll goes."""
        me, most = self.actor, 10 * self.die.sides
        if not me.has_condition(Condition.BLINDED):
            return most
        senses = [me.blindsight_ft, *(e.blindsight_ft for e in me.effects.active)]
        return min(most, max(senses))

    def _perform(self, rng: Rng) -> None:
        me, chosen = self.actor, self.choices
        feet = min(int(chosen["feet"]), self._sees())
        for of in chosen["of"][:1]:
            if self._space(of, feet) is None:
                return
            me.resources.spend(ENERGY)
            space = self._space(of, min(feet, 10 * self.die.roll(rng)))
            if space is not None:
                resolve_follow_up(self.world, self.ID, Teleport(me, space))

    def _space(self, of: Combatant, feet: int) -> Cell | None:
        """The farthest unoccupied space in sight within `feet`, straight away
        from `of`, or straight toward it and no farther than beside it."""
        me, world, toward = self.actor, self.world, self.choices["way"] == "toward"
        there = Cell(of.position.x, of.position.y)
        others = [one for one in world if one is not me and not one.dead]
        full = set(world.opaque).union(
            *(footprint(one.position, one.size) for one in others)
        )
        dx, dy = compass_step(there, of.size, me.position, me.size)
        space, found = me.position, None
        for _ in range(feet // CELL_SIZE_FT):
            if toward:
                dx, dy = compass_step(space, me.size, there, of.size)
            space = Cell(space.x + dx, space.y + dy)
            if toward and not distance_ft(
                space, there, origin_size=me.size, destination_size=of.size
            ):
                break
            seen = has_line_of_sight(me.position, space, opaque=world.opaque)
            if seen and full.isdisjoint(footprint(space, me.size)):
                found = space
        return found
