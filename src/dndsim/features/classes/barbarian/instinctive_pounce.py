"""Instinctive Pounce (XPHB 53)."""

from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.enter_rage import EnterRage
from dndsim.features.params import Param
from dndsim.hooks.contexts import MoveUpTo, Referee

__all__ = ["InstinctivePounce"]


class InstinctivePounce(Feature):
    """A walk of half the owner's Speed as it enters a Rage, which provokes as
    any walk does."""

    __slots__ = ()

    ID = "barbarian.instinctive_pounce"
    CLASS = "Barbarian"
    LEVEL = 7
    RIDES: ClassVar[tuple[str, ...]] = (EnterRage.ID,)
    PARAMS = (
        Param(
            "pounce",
            "where to, up to half your Speed; `hold` stays",
            moves=True,
            default="hold",
        ),
    )
    SOURCE_REF = (
        "XPHB 53",
        "As part of the Bonus Action you take to enter your Rage, you can move up to "
        "half your Speed.",
    )
    EXPECTATION = "Movement: nobody walks in a trial"

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        """Asks for the walk, which spares nobody."""
        me = self.creature
        walk = MoveUpTo(me, me.speed_ft // 2, command.choices["pounce"], spared=())
        referee.ask(self.ID, walk)
