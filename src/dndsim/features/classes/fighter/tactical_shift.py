"""Tactical Shift (XPHB 92)."""

from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.second_wind import CatchBreath
from dndsim.features.params import Param
from dndsim.hooks.contexts import MoveUpTo, Referee

__all__ = ["TacticalShift"]


class TacticalShift(Feature):
    """A walk of half the owner's Speed with its Second Wind, which provokes
    nobody."""

    __slots__ = ()

    ID = "fighter.tactical_shift"
    CLASS = "Fighter"
    LEVEL = 5
    RIDES: ClassVar[tuple[str, ...]] = (CatchBreath.ID,)
    PARAMS = (
        Param(
            "shift",
            "where to, up to half your Speed; `hold` stays",
            moves=True,
            default="hold",
        ),
    )
    SOURCE_REF = (
        "XPHB 92",
        "Whenever you activate your Second Wind with a Bonus Action, you can move up "
        "to half your Speed without provoking Opportunity Attacks.",
    )
    EXPECTATION = "Movement: nobody walks in a trial"

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        """Asks for the walk."""
        me = self.creature
        walk = MoveUpTo(me, me.speed_ft // 2, command.choices["shift"])
        referee.ask(self.ID, walk)
