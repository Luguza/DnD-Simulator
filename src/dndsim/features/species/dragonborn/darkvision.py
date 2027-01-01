"""Darkvision, a Dragonborn's (XPHB 187)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["Darkvision"]


class Darkvision(Feature):
    """A sense for the dark, on a field that is lit everywhere."""

    __slots__ = ()

    ID = "species.dragonborn.darkvision"
    SOURCE_REF = ("XPHB 187", "You have Darkvision with a range of 60 feet.")
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is dark, and no sense is Darkvision: its 60 feet (#39 LIGHT)",
    )
    EXPECTATION = "Darkness: a trial has none"
