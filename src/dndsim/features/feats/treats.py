"""`EatTreat`, the Bonus Action of Chef's Bolstering Treats (XPHB 202)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.engine.healing import grant_temp_hp
from dndsim.rules.enums import ActionCost

__all__ = ["EatTreat"]


class EatTreat(Action[None]):
    """Eats one of the actor's own treats. Refused when it would give no more
    Temporary Hit Points than the actor has."""

    __slots__ = ()

    ID: ClassVar[str] = "feat.chef"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        me = self.actor
        return me.resources.can_spend(self.ID) and me.temp_hp < me.proficiency_bonus

    def _perform(self, rng: Rng) -> None:
        me = self.actor
        me.resources.spend(self.ID)
        grant_temp_hp(me, me.proficiency_bonus)
