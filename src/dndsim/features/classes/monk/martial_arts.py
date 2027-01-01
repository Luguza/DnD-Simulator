"""Martial Arts (XPHB 101). `monk_weapons.py` is its rule."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["MartialArts"]


class MartialArts(Feature):
    """Names the Monk weapons, and asks for them and for no armor of each of its
    three benefits, which are features of their own."""

    __slots__ = ()

    ID = "monk.martial_arts"
    CLASS = "Monk"
    SOURCE_REF = (
        "XPHB 101",
        "Your practice of martial arts gives you mastery of combat styles that use "
        "your Unarmed Strike and Monk weapons, which are the following: Simple Melee "
        "Weapons. Martial Melee Weapons that have the Light property. You gain the "
        "following benefits while you are unarmed or wielding only Monk weapons and "
        "you aren't wearing armor or wielding a Shield. Bonus Unarmed Strike. Martial "
        "Arts Die. Dexterous Attacks.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "worn armor is told by its Armor Class above 10, which natural armour shares, "
        "so a creature in natural armour has none of the benefits",
    )
    EXPECTATION = "A condition on three other features, which are measured themselves"
