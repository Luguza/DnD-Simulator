"""Darkvision, a Dwarf's (XPHB 188)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["Darkvision"]


class Darkvision(Feature):
    """A sense for the dark, on a field that is lit everywhere."""

    __slots__ = ()

    ID = "species.dwarf.darkvision"
    SOURCE_REF = ("XPHB 188", "You have Darkvision with a range of 120 feet.")
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is dark, and no sense is Darkvision: its 120 feet (#39 LIGHT)",
    )
    EXPECTATION = "Darkness: a trial has none"
