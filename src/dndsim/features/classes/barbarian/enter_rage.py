"""`EnterRage`, the Bonus Action that enters or extends a Rage (XPHB 51).
`docs/decisions.md` § w3d."""

from typing import TYPE_CHECKING, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.rules.enums import ActionCost

if TYPE_CHECKING:
    from dndsim.features.classes.barbarian.rage import Rage

__all__ = ["EnterRage"]


class EnterRage(Action[None]):
    """Enters a Rage for one use, or "Take a Bonus Action to extend your
    Rage" for none while one is active. What rides it is part of entering."""

    __slots__ = ("rage",)

    ID: ClassVar[str] = "barbarian.rage"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, rage: "Rage") -> None:
        super().__init__(actor)
        self.rage = rage

    def _active(self) -> Raging | None:
        return next((e for e in self.actor.effects if type(e) is Raging), None)

    def _permits(self) -> bool:
        if self._active() is not None:
            return True
        actor = self.actor
        # Heavy armour is the shape with no ability added (`Armour.heavy()`).
        return bool(actor.armour.abilities) and actor.resources.can_spend(self.rage.ID)

    def _perform(self, rng: Rng) -> None:
        active = self._active()
        if active is not None:
            active.refresh()
            return
        actor = self.actor
        actor.resources.spend(self.rage.ID)
        duration = Duration.until_end_of_next_turn_of(actor.initiative)
        actor.effects.apply(Raging(actor, duration=duration, bonus=self.rage.bonus))
        self.take_riders(rng)
