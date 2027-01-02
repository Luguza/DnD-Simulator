"""`ApplyPoison`, the Bonus Action of Poisoner (XPHB 206)."""

from typing import TYPE_CHECKING, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.saves import save_dc
from dndsim.features.feats.poisoned_weapon import PoisonedWeapon
from dndsim.rules.enums import ActionCost

if TYPE_CHECKING:
    from dndsim.features.feats.poisoner import Poisoner

__all__ = ["ApplyPoison"]


class ApplyPoison(Action[None]):
    """Puts a dose on the first weapon held that has none, the main hand's
    first."""

    __slots__ = ("poisoner",)

    ID: ClassVar[str] = "feat.poisoner"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, poisoner: "Poisoner") -> None:
        super().__init__(actor)
        self.poisoner = poisoner

    def _clean(self) -> list[Weapon]:
        poisoned = {
            effect.weapon.name
            for effect in self.actor.effects
            if isinstance(effect, PoisonedWeapon)
        }
        return [held for held in self.actor.held if held.name not in poisoned]

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID) and bool(self._clean())

    def _perform(self, rng: Rng) -> None:
        actor, weapon = self.actor, self._clean()[0]
        actor.resources.spend(self.ID)
        dc = save_dc(actor, self.poisoner.raised)
        actor.effects.apply(PoisonedWeapon(actor, weapon, dc=dc, source=self.ID))
