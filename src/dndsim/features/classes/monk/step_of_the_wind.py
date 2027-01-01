"""Step of the Wind (XPHB 101)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage
from dndsim.core.rng import Rng
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.rules.enums import ActionCost

__all__ = ["FocusedStep", "StepDash", "StepOfTheWind"]


class StepDash(Dash):
    """The Dash action, as a Bonus Action."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.step_of_the_wind"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION


class FocusedStep(Dash):
    """The Dash and the Disengage action, as a Bonus Action and a Focus Point. What
    rides it follows them."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.step_of_the_wind_focus"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return has_point(self.actor) and super()._permits()

    def _perform(self, rng: Rng) -> None:
        spend_point(self.actor)
        super()._perform(rng)
        self.fold(Disengage(self.actor), rng=rng)
        self.take_riders(rng)


class StepOfTheWind(Feature):
    """Offers the one that is free and the one that is not."""

    __slots__ = ()

    ID = StepDash.ID
    CLASS = "Monk"
    LEVEL = 2
    COMMANDS: ClassVar[tuple[str, ...]] = (StepDash.ID, FocusedStep.ID)
    SOURCE_REF = (
        "XPHB 101",
        "You can take the Dash action as a Bonus Action. Alternatively, you can expend "
        "1 Focus Point to take both the Disengage and Dash actions as a Bonus Action, "
        "and your jump distance is doubled for the turn.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nobody jumps on the field: the doubled jump distance (SPEED)",
    )
    EXPECTATION = "Movement and Opportunity Attacks: nobody moves in a trial"

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both."""
        return (StepDash(self.creature), FocusedStep(self.creature))
