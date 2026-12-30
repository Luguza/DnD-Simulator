"""`Transport`, the Magic action of Telekinetic Movement, and `RestoreTransport`
(XPHB 98)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.follow_ups import resolve_follow_up
from dndsim.engine.world import World
from dndsim.features.classes.fighter.psi_warrior.restore_use import RestoreUse
from dndsim.hooks.contexts import Combatant, Pull, Push
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["RestoreTransport", "Transport"]


class Transport(Action[None]):
    """Moves the first creature chosen that is an ally in sight within 30 feet,
    up or down, on none of its own movement."""

    __slots__ = ("world",)

    ID: ClassVar[str] = "fighter.psi_warrior.telekinetic_movement"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.MAGIC

    def __init__(self, actor: Creature, world: World) -> None:
        super().__init__(actor)
        self.world = world

    def _willing(self) -> tuple[Combatant, ...]:
        """Whom it can move: an ally is willing, and nobody else."""
        me = self.actor
        near = me.within(30)
        return tuple(one for one in near if one.is_ally_of(me) and me.can_see(one))

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID) and bool(self._willing())

    def _perform(self, rng: Rng) -> None:
        self.actor.resources.spend(self.ID)
        willing, chosen = self._willing(), self.choices
        targets = [one for one in chosen["creatures"] if one in willing]
        feet = min(int(chosen["feet"]), 30)
        move = Push if chosen["way"] == "away" else Pull
        for target, of in zip(targets[:1], chosen["of"], strict=False):
            resolve_follow_up(self.world, self.ID, move(target, of, feet))


class RestoreTransport(RestoreUse):
    """Restores the use of `Transport`."""

    __slots__ = ()

    ID: ClassVar[str] = "fighter.psi_warrior.telekinetic_movement_restore"
    USE = Transport.ID
