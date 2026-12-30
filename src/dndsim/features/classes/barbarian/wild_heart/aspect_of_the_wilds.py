"""Aspect of the Wilds (XPHB 55)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["AspectOfTheWilds"]


class AspectOfTheWilds(Feature):
    """None of its three options matters on an open, lit and dry field."""

    __slots__ = ()

    ID = "barbarian.wild_heart.aspect_of_the_wilds"
    CLASS = "Barbarian"
    SUBCLASS = "Wild Heart"
    LEVEL = 6
    SOURCE_REF = (
        "XPHB 55",
        "You gain one of the following options of your choice. Whenever you finish "
        "a Long Rest, you can change your choice. Owl. You have Darkvision with a "
        "range of 60 feet. If you already have Darkvision, its range increases by "
        "60 feet. Panther. You have a Climb Speed equal to your Speed. Salmon. You "
        "have a Swim Speed equal to your Speed.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is dark, and no sense is Darkvision: the Owl's (#39 LIGHT)",
        "no square is climbed, and no creature has a Climb Speed: the Panther's "
        "(TERRAIN)",
        "no square is water: the Salmon's Swim Speed (TERRAIN)",
    )
    EXPECTATION = "Darkness, climbing and swimming: a trial has none"
