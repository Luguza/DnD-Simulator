"""`SproutWings`, the Bonus Action of Draconic Flight, and `Winged`, which it leaves
(XPHB 187)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import ConditionContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["SproutWings", "Winged"]


class Winged(Effect):
    """A Fly Speed equal to its owner's Speed, until the owner is Incapacitated."""

    __slots__ = ("creature",)

    ID = "species.dragonborn.winged"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 187",
        "As a Bonus Action, you sprout spectral wings on your back that last for 10 "
        "minutes or until you retract the wings (no action required) or have the "
        "Incapacitated condition. During that time, you have a Fly Speed equal to your "
        "Speed.",
    )
    FLIES_TIMES_SPEED = 1

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner, duration=Duration.minutes(10), caster=owner)
        self.creature = owner

    @hook("on_condition_gained")
    def fold_up(self, ctx: ConditionContext) -> R:
        """Ends it once its owner is Incapacitated."""
        if not self.creature.incapacitated:
            return R.SKIPPED
        self.creature.effects.remove(self)
        return R.APPLIED


class SproutWings(Action[None]):
    """Expends the use for `Winged`."""

    __slots__ = ()

    ID: ClassVar[str] = "species.dragonborn.draconic_flight"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        self.actor.resources.spend(self.ID)
        self.actor.effects.apply(Winged(self.actor))
