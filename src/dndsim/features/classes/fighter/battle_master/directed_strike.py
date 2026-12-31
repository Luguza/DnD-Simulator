"""`Direct`, the attack of the Attack action that Commander's Strike replaces, and
`Directed`, the die it gives (XPHB 94)."""

from collections.abc import Collection
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.follow_ups import FollowUpAttack, resolve_follow_up
from dndsim.engine.observers import action_refused, action_taken
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
)
from dndsim.features.classes.fighter.battle_master.companions import companions
from dndsim.hooks.contexts import HitContext, MakeAttack
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["Direct", "Directed"]


class Directed(Effect):
    """`die` on the damage of its owner's hits, for as long as `Direct` leaves it
    there: one attack."""

    __slots__ = ("die",)

    ID = "maneuver.directed"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 94",
        "adding the Superiority Die to the attack's damage roll on a hit.",
    )

    def __init__(self, owner: Creature, die: Dice) -> None:
        super().__init__(owner, duration=Duration.until_end_of_current_turn())
        self.die = die

    @hook("on_hit")
    def add_die(self, ctx: HitContext) -> R:
        """Adds the die."""
        ctx.damage.add(dice=self.die)
        return R.APPLIED


class Direct(Action[None]):
    """One attack of the Attack action, replaced: the first companion chosen that
    can attack one of the targets chosen does, with its Reaction, with what it
    holds or else an Unarmed Strike. When none can, the die and the Reaction are
    kept and the attack is forgone."""

    __slots__ = ("world",)

    ID: ClassVar[str] = "maneuver.commanders_strike"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.ATTACK
    ATTACKS: ClassVar[int] = 1

    def __init__(self, actor: Creature, world: World) -> None:
        super().__init__(actor)
        self.world = world

    def _order(
        self, allies: Collection[Any], targets: Collection[Any]
    ) -> FollowUpAttack | None:
        """The attack to ask for: the first that can be made."""
        willing = companions(self.actor, self.world)
        attacks = (
            FollowUpAttack(ally, target, weapon=weapon, world=self.world)
            for ally in allies
            if ally in willing and ally.economy.can_spend(ActionCost.REACTION)
            for target in targets
            if target is not ally
            for weapon in ally.held or (UNARMED_STRIKE,)
        )
        return next((attack for attack in attacks if attack.is_legal()), None)

    def _permits(self) -> bool:
        me, world = self.actor, self.world
        everyone = companions(me, world), enemies_of(world, me)
        return has_die(me) and self._order(*everyone) is not None

    def _perform(self, rng: Rng) -> None:
        cost, chosen = ActionCost.REACTION, self.choices
        order = self._order(chosen["companion"], chosen["target"])
        if order is None or action_refused(order.actor, self.ID, None, cost):
            return
        ally = order.actor
        # What answered may have spent it, or left the attack impossible.
        if not (ally.economy.can_spend(cost) and order.is_legal()):
            return
        die = Directed(ally, spend_die(self.actor))
        ally.economy.spend(cost)
        ally.effects.apply(die)
        request = MakeAttack(ally, order.target, order.weapon)
        resolve_follow_up(self.world, self.ID, request)
        if die in ally.effects:
            ally.effects.remove(die)
        action_taken(ally, self.ID, None, cost)
