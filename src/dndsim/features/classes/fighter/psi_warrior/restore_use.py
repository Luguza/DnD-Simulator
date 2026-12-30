"""`RestoreUse`, a Psionic Energy Die for a spent use of a power (XPHB 98, 99)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.features.classes.fighter.psi_warrior.psionic_power import ENERGY
from dndsim.rules.enums import ActionCost

__all__ = ["RestoreUse"]


class RestoreUse(Action[None]):
    """Expends a die to restore the use of the pool `USE`, once it is spent. A
    subclass is one power's."""

    __slots__ = ()

    COST: ClassVar[ActionCost | None] = None
    USE: ClassVar[str]

    def _permits(self) -> bool:
        resources = self.actor.resources
        return not resources.can_spend(self.USE) and resources.can_spend(ENERGY)

    def _perform(self, rng: Rng) -> None:
        self.actor.resources.spend(ENERGY)
        self.actor.resources.restore(self.USE)
