"""`Jaunt`, the Bonus Action of Cloud's Jaunt (XPHB 192)."""

from typing import ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.geometry import (
    Cell,
    clearance,
    distance_ft,
    footprint,
    has_line_of_sight,
)
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.follow_ups import resolve_follow_up
from dndsim.engine.world import World
from dndsim.features.species.goliath.giant_ancestry import has_use, spend_use
from dndsim.hooks.contexts import Combatant, Teleport
from dndsim.rules.constants import CELL_SIZE_FT
from dndsim.rules.enums import ActionCost, Condition

__all__ = ["Jaunt"]

_RANGE_FT: Final = 30


class Jaunt(Action[None]):
    """Teleports the actor up to 30 feet, for a use; for none when no space it could
    go to is better than the one it has."""

    __slots__ = ("world",)

    ID: ClassVar[str] = "species.goliath.clouds_jaunt"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, world: World) -> None:
        super().__init__(actor)
        self.world = world

    def _permits(self) -> bool:
        return has_use(self.actor) and self._sees() >= CELL_SIZE_FT

    def _sees(self) -> int:
        """How far off it sees a space, as far as it can go."""
        me = self.actor
        if not me.has_condition(Condition.BLINDED):
            return _RANGE_FT
        senses = [me.blindsight_ft, *(e.blindsight_ft for e in me.effects.active)]
        return min(_RANGE_FT, max(senses))

    def _perform(self, rng: Rng) -> None:
        me = self.actor
        for of in self.choices["of"][:1]:
            space = self._space(of)
            if space != me.position:
                spend_use(me)
                resolve_follow_up(self.world, self.ID, Teleport(me, space))

    def _space(self, of: Combatant) -> Cell:
        """The unoccupied space in sight that is farthest from `of`, or nearest to
        it, and of several the one nearest to the actor, its own included."""
        me, opaque, feet = self.actor, self.world.opaque, self._sees()
        here, there = me.position, Cell(of.position.x, of.position.y)
        sign = 1 if self.choices["way"] == "toward" else -1
        filled = set(opaque)
        for one in self.world:
            if one is not me and not one.dead:
                filled.update(footprint(one.position, one.size))
        free, steps = clearance(me.size, filled), feet // CELL_SIZE_FT
        around = range(-steps, steps + 1)

        def worth(space: Cell) -> tuple[int, int]:
            off = distance_ft(
                space, there, origin_size=me.size, destination_size=of.size
            )
            return sign * off, distance_ft(here, space)

        spaces = (Cell(here.x + x, here.y + y) for x in around for y in around)
        seen = (
            space
            for space in spaces
            if distance_ft(here, space) <= feet
            and free(space)
            and has_line_of_sight(here, space, opaque=opaque)
        )
        return min((here, *seen), key=worth)
