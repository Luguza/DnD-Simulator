"""Cunning Action (XPHB 129): Dash and Disengage as a Bonus Action."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage, disengaged
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.rules.enums import ActionCost

__all__ = ["CunningAction", "CunningDash", "CunningDisengage"]


class CunningDash(Dash):
    """The Dash action, as a Bonus Action."""

    __slots__ = ()

    ID: ClassVar[str] = "rogue.cunning_action_dash"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION


class CunningDisengage(Disengage):
    """The Disengage action, as a Bonus Action, and not while a Disengage
    already holds."""

    __slots__ = ()

    ID: ClassVar[str] = "rogue.cunning_action_disengage"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return not disengaged(self.actor)


class CunningAction(Feature):
    """Offers the owner two of the three actions for a Bonus Action."""

    __slots__ = ()

    ID = "rogue.cunning_action"
    CLASS = "Rogue"
    LEVEL = 2
    COMMANDS: ClassVar[tuple[str, ...]] = (CunningDash.ID, CunningDisengage.ID)
    SOURCE_REF = (
        "XPHB 129",
        "Your quick thinking and agility allow you to move and act quickly. On "
        "your turn, you can take one of the following actions as a Bonus Action: "
        "Dash, Disengage, or Hide.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no Command is the Hide action, at any cost: taking Hide as a Bonus Action "
        "(#39)",
    )
    EXPECTATION = "Movement and Opportunity Attacks: nobody moves in a trial"

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both actions."""
        return (CunningDash(self.creature), CunningDisengage(self.creature))
