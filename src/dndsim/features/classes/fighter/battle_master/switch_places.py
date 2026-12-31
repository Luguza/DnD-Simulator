"""`SwitchPlaces`, the Command of Bait and Switch (XPHB 94)."""

from typing import TYPE_CHECKING, ClassVar

from dndsim.actions.base import Action
from dndsim.actions.unarmed import loosen_grapples
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.d20 import settle
from dndsim.engine.triggers import walk_provoking
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
)
from dndsim.features.classes.fighter.battle_master.raised_ac import RaisedAC
from dndsim.features.classes.fighter.battle_master.switching import (
    feet_to_switch,
    partners,
)
from dndsim.hooks.contexts import MoveContext
from dndsim.hooks.definitions import ON_MOVE
from dndsim.rules.enums import ActionCost

if TYPE_CHECKING:
    from dndsim.features.classes.fighter.battle_master.bait_and_switch import (
        BaitAndSwitch,
    )

__all__ = ["SwitchPlaces"]


class SwitchPlaces(Action[None]):
    """The actor and the first ally chosen that can switch places do, once a turn.
    The die and the movement are kept when none can."""

    __slots__ = ("feature", "world")

    ID: ClassVar[str] = "maneuver.bait_and_switch"
    COST: ClassVar[ActionCost | None] = None

    def __init__(self, actor: Creature, world: World, feature: "BaitAndSwitch") -> None:
        super().__init__(actor)
        self.world = world
        self.feature = feature

    def _permits(self) -> bool:
        me, used = self.actor, self.feature.used_on
        return used != me.effects.now and has_die(me) and bool(partners(me, self.world))

    def _perform(self, rng: Rng) -> None:
        me, chosen = self.actor, self.choices["creature"]
        # Also when nobody chosen can, or the policy would choose it again.
        self.feature.used_on = me.effects.now
        found = [one for one in partners(me, self.world) if one in chosen]
        if not found:
            return
        other = min(found, key=chosen.index)
        rolled = spend_die(me).roll(rng)
        with one_event(me):
            self._switch(other)
            gains = me if self.choices["gains"] == "you" else other
            gains.effects.apply(RaisedAC(gains, caster=me, rolled=rolled))

    def _switch(self, other: Creature) -> None:
        """A move of the actor's own, and none of `other`'s."""
        me, world = self.actor, self.world
        here, there = me.position, other.position
        costs = (feet_to_switch(me),)
        walk_provoking(me, (there,), world, provokes=False, costs=costs)
        walk_provoking(other, (here,), world, provokes=False, charge=False)
        for one in (me, other):
            loosen_grapples(world, one)
        moved = MoveContext(creature=me, route=(there,), distance_ft=5)
        me.dispatch(ON_MOVE, moved)
        settle(moved, "vetoed at on_move: the two have switched already.", me)
        moved.close()
