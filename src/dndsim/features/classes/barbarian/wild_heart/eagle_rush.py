"""`EagleRush`, the Bonus Action of Rage of the Wilds' Eagle (XPHB 55)."""

from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage
from dndsim.core.rng import Rng
from dndsim.features.classes.barbarian.wild_heart.wild_rage import Eagle
from dndsim.rules.enums import ActionCost

__all__ = ["EagleRush", "rush"]


class EagleRush(Action[None]):
    """ "While your Rage is active, you can take a Bonus Action to take both of
    those actions", once the Eagle was chosen for that Rage."""

    __slots__ = ()

    ID: ClassVar[str] = "barbarian.wild_heart.rage_of_the_wilds"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return any(isinstance(effect, Eagle) for effect in self.actor.effects)

    def _perform(self, rng: Rng) -> None:
        rush(self, rng)


def rush(command: Action[Any], rng: Rng) -> None:
    """Take the Disengage and Dash actions as part of `command`."""
    command.fold(Disengage(command.actor), rng=rng)
    command.fold(Dash(command.actor), rng=rng)
