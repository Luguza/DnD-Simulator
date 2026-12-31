"""Lunging Attack, a Battle Master maneuver (XPHB 95). `lunging.py` is what it
leaves."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.core.rng import Rng
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
)
from dndsim.features.classes.fighter.battle_master.lunging import Lunging
from dndsim.rules.enums import ActionCost

__all__ = ["LungingAttack", "LungingDash"]


class LungingDash(Dash):
    """The Dash action as a Bonus Action and a die, which leaves `Lunging`."""

    __slots__ = ()

    ID: ClassVar[str] = "maneuver.lunging_attack"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return has_die(self.actor) and super()._permits()

    def _perform(self, rng: Rng) -> None:
        spend_die(self.actor)
        super()._perform(rng)
        self.actor.effects.apply(Lunging(self.actor))


class LungingAttack(Feature):
    """Offers `LungingDash`."""

    __slots__ = ()

    ID = LungingDash.ID
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 95, 93",
        "As a Bonus Action, you can expend one Superiority Die and take the Dash "
        "action. If you move at least 5 feet in a straight line immediately before "
        "hitting with a melee attack as part of the Attack action on this turn, you "
        "can add the Superiority Die to the attack's damage roll. Combat Superiority. "
        "You can use only one maneuver per attack.",
    )
    # No profile: a rider on one hit, and no key is the Dash action.
    EXPECTATION = "The move before the hit: nobody walks in a trial"

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`LungingDash`."""
        return (LungingDash(self.creature),)
