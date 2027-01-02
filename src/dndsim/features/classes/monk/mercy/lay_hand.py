"""The two Commands of Hand of Healing (XPHB 104)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.features.classes.monk.flurry_of_blows import Flurry, FlurryOfBlows
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.features.classes.monk.mercy.flurry_of_healing_and_harm import spend_use
from dndsim.features.classes.monk.mercy.healing_touch import HealingTouch
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["HealingFlurry", "LayHand"]


class LayHand(Action[None]):
    """The Magic action. The point is kept when nobody chosen needs it."""

    __slots__ = ("touch",)

    ID: ClassVar[str] = "monk.mercy.hand_of_healing"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.MAGIC

    def __init__(self, touch: HealingTouch) -> None:
        super().__init__(touch.creature)
        self.touch = touch

    def _permits(self) -> bool:
        return has_point(self.actor) and bool(self.touch.patients())

    def _perform(self, rng: Rng) -> None:
        one = self.touch.chosen(self.choices)
        if one is not None:
            spend_point(self.actor)
            self.touch.heal(one, self.choices, rng)


class HealingFlurry(Flurry):
    """A Flurry of Blows whose first strikes are replaced: one, or as many as chosen
    for a use of Flurry of Healing and Harm. It needs no enemy within reach."""

    __slots__ = ("healed", "touch")

    ID: ClassVar[str] = "monk.mercy.hand_of_healing_flurry"

    def __init__(self, flurry: FlurryOfBlows, touch: HealingTouch) -> None:
        super().__init__(flurry, touch.world)
        self.touch = touch
        self.healed = 0

    def _permits(self) -> bool:
        return has_point(self.actor) and bool(self.touch.patients())

    def _perform(self, rng: Rng) -> None:
        if self.touch.chosen(self.choices) is not None or super()._permits():
            super()._perform(rng)

    def strike(self, rng: Rng, which: str = "") -> None:
        """Heals in the place of the strike, while there is somebody to heal."""
        more = self.healed < self.choices["heals"]
        one = self.touch.chosen(self.choices) if more else None
        if one is None or (self.healed == 1 and not spend_use(self.actor)):
            super().strike(rng, which)
            return
        self.healed += 1
        self.touch.heal(one, self.choices, rng)
