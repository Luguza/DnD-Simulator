"""Shadow Step (XPHB 105). `improved_shadow_step.py` is the one that needs no
shadow."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["ShadowStep"]


class ShadowStep(Feature):
    """A teleport from shadow to shadow, on a field that has none."""

    __slots__ = ()

    ID = "monk.shadow.shadow_step"
    CLASS = "Monk"
    SUBCLASS = "Shadow"
    LEVEL = 6
    SOURCE_REF = (
        "XPHB 105",
        "While entirely within Dim Light or Darkness, you can use a Bonus Action to "
        "teleport up to 60 feet to an unoccupied space you can see that is also in Dim "
        "Light or Darkness. You then have Advantage on the next melee attack you make "
        "before the end of the current turn.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "every square is in Bright Light: the Bonus Action is never to be had, nor the "
        "teleport and the Advantage that come with it (LIGHT)",
    )
    EXPECTATION = "Dim Light and Darkness: a trial has none"
