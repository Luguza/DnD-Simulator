"""Darkvision, a benefit of Shadow Arts (XPHB 105)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["Darkvision"]


class Darkvision(Feature):
    """A sense for the dark, on a field that is lit everywhere."""

    __slots__ = ()

    ID = "monk.shadow.darkvision"
    CLASS = "Monk"
    SUBCLASS = "Shadow"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 105",
        "You gain Darkvision with a range of 60 feet. If you already have Darkvision, "
        "its range increases by 60 feet.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is dark, and no sense is Darkvision: its 60 feet, or 60 more "
        "(#39 LIGHT)",
    )
    EXPECTATION = "Darkness: a trial has none"
