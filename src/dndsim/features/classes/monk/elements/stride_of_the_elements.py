"""Stride of the Elements (XPHB 106)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.base import Feature
from dndsim.features.classes.monk.elements.attuned import Attuned
from dndsim.hooks.contexts import EffectContext
from dndsim.hooks.decorator import R, hook

__all__ = ["StrideOfTheElements", "Striding"]


class Striding(Effect):
    """A Fly Speed and a Swim Speed equal to its owner's Speed."""

    __slots__ = ("speed",)

    ID = "monk.elements.striding"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.speed = owner.stats.speed_ft

    @property
    def fly_speed_ft(self) -> int:
        """The Speed of the stat block, which changes as Speed does."""
        return self.speed

    @property
    def swim_speed_ft(self) -> int:
        """The same."""
        return self.speed


class StrideOfTheElements(Feature):
    """`Striding`, for as long as the owner is `Attuned`."""

    __slots__ = ()

    ID = "monk.elements.stride_of_the_elements"
    CLASS = "Monk"
    SUBCLASS = "Elements"
    LEVEL = 11
    SOURCE_REF = (
        "XPHB 106",
        "While your Elemental Attunement is active, you also have a Fly Speed and a "
        "Swim Speed equal to your Speed.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is water: the Swim Speed takes its owner nowhere (TERRAIN)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "it flies along the ground, over nobody and in everybody's reach: the grid "
        "has no height (SPEED)",
    )
    # No profile: no key is a way to move.
    EXPECTATION = "Movement: nobody moves in a trial"

    @hook("on_effect_applied")
    def rise(self, ctx: EffectContext) -> R:
        """Gives both with Elemental Attunement."""
        if not isinstance(ctx.effect, Attuned):
            return R.SKIPPED
        ctx.apply_effect(self.owner, Striding(self.creature))
        return R.APPLIED

    @hook("on_effect_expired")
    def land(self, ctx: EffectContext) -> R:
        """Takes both away with it."""
        effects = self.creature.effects
        held = [effect for effect in effects if isinstance(effect, Striding)]
        if not held or not isinstance(ctx.effect, Attuned):
            return R.SKIPPED
        effects.remove(held[0])
        return R.APPLIED
