"""Adrenaline Rush (XPHB 195)."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.healing import grant_temp_hp
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.rules.enums import ActionCost, RecoveryTrigger

__all__ = ["AdrenalineRush", "Rush"]

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, ALL),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class Rush(Dash):
    """The Dash action, as a Bonus Action, and Temporary Hit Points, for a use. They
    are to be had at Speed 0 too, where the Dash adds no movement."""

    __slots__ = ()

    ID: ClassVar[str] = "species.orc.adrenaline_rush"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        me = self.actor
        me.resources.spend(self.ID)
        if me.pace_ft > 0:
            super()._perform(rng)
        grant_temp_hp(me, me.proficiency_bonus)


class AdrenalineRush(Feature):
    """The uses, and `Rush`, which expends them."""

    __slots__ = ()

    ID = Rush.ID
    COMMANDS: ClassVar[tuple[str, ...]] = (Rush.ID,)
    SOURCE_REF = (
        "XPHB 195",
        "You can take the Dash action as a Bonus Action. When you do so, you gain a "
        "number of Temporary Hit Points equal to your Proficiency Bonus. You can use "
        "this trait a number of times equal to your Proficiency Bonus, and you regain "
        "all expended uses when you finish a Short or Long Rest.",
    )
    # No profile: no key is movement or Temporary Hit Points.
    EXPECTATION = "Movement and Temporary Hit Points, which no measure counts"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        uses = owner.proficiency_bonus
        owner.resources.add(ResourceSpec(self.ID, "Adrenaline Rush", uses, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Rush`."""
        return (Rush(self.creature),)
