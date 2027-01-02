"""Light Bearer (XPHB 186)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["LightBearer"]


class LightBearer(Feature):
    """The Light cantrip, on a field that is lit everywhere."""

    __slots__ = ()

    ID = "species.aasimar.light_bearer"
    SOURCE_REF = (
        "XPHB 186",
        "You know the Light cantrip. Charisma is your spellcasting ability for it.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nothing casts, and no square is dark: the Light cantrip, by Charisma, from "
        "character level 1 (LIGHT)",
    )
    EXPECTATION = "Darkness: a trial has none"
