"""Stonecunning (XPHB 188)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["Stonecunning"]


class Stonecunning(Feature):
    """Tremorsense on stone, on a field that is not said to be any."""

    __slots__ = ()

    ID = "species.dwarf.stonecunning"
    SOURCE_REF = (
        "XPHB 188",
        "As a Bonus Action, you gain Tremorsense with a range of 60 feet for 10 "
        "minutes. You must be on a stone surface or touching a stone surface to use "
        "this Tremorsense. The stone can be natural or worked. You can use this Bonus "
        "Action a number of times equal to your Proficiency Bonus, and you regain all "
        "expended uses when you finish a Long Rest.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is stone, which the Tremorsense asks for: the Bonus Action, its 60 "
        "feet for 10 minutes and its uses, which would be spent on nothing (TERRAIN)",
    )
    EXPECTATION = "Stone: a trial has none"
