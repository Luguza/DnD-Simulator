"""`Leap`, the Bonus Action of Psi-Powered Leap, `Soaring`, which it leaves, and
`RestoreLeap` (XPHB 99)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.classes.fighter.psi_warrior.restore_use import RestoreUse
from dndsim.rules.enums import ActionCost

__all__ = ["Leap", "RestoreLeap", "Soaring"]


class Soaring(Effect):
    """A Fly Speed of twice its owner's Speed, whatever that is now."""

    __slots__ = ("creature",)

    ID = "fighter.psi_warrior.soaring"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 99",
        "you gain a Fly Speed equal to twice your Speed until the end of the current "
        "turn.",
    )

    def __init__(self, owner: Creature, *, duration: Duration) -> None:
        super().__init__(owner, duration=duration)
        self.creature = owner

    @property
    def fly_speed_ft(self) -> int:
        """What changes Speed changes this as well, once: the stat block's Speed
        and the Speed before it is doubled or halved come to twice the Speed now
        with it."""
        return self.creature.stats.speed_ft + self.creature.unscaled_speed_ft


class Leap(Action[None]):
    """Leaves `Soaring` until the end of the turn."""

    __slots__ = ()

    ID: ClassVar[str] = "fighter.psi_warrior.psi_powered_leap"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        actor = self.actor
        actor.resources.spend(self.ID)
        rest = Duration.until_end_of_current_turn()
        actor.effects.apply(Soaring(actor, duration=rest))


class RestoreLeap(RestoreUse):
    """Restores the use of `Leap`."""

    __slots__ = ()

    ID: ClassVar[str] = "fighter.psi_warrior.psi_powered_leap_restore"
    USE = Leap.ID
