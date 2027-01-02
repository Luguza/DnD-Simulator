"""`SpeedyRecovery`, the Bonus Action of Durable (XPHB 203)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.resources import HIT_POINT_DICE
from dndsim.engine.healing import heal
from dndsim.rules.enums import ActionCost

__all__ = ["SpeedyRecovery"]


class SpeedyRecovery(Action[None]):
    """Regains a Hit Point Die's roll. Refused at full Hit Points."""

    __slots__ = ()

    ID: ClassVar[str] = "feat.durable"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        me = self.actor
        return me.hp < me.max_hp and me.resources.can_spend(HIT_POINT_DICE)

    def _perform(self, rng: Rng) -> None:
        me = self.actor
        die = me.resources[HIT_POINT_DICE].spec.die
        me.resources.spend(HIT_POINT_DICE)
        heal(me, rng=rng, dice=die, healer=me)
