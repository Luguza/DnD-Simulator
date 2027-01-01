"""Darkness, a benefit of Shadow Arts (XPHB 105)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["Darkness"]


class Darkness(Feature):
    """Nothing casts a spell, and no area lasts or is dark."""

    __slots__ = ()

    ID = "monk.shadow.darkness"
    CLASS = "Monk"
    SUBCLASS = "Shadow"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 105",
        "You can expend 1 Focus Point to cast the Darkness spell without spell "
        "components. You can see within the spell's area when you cast it with this "
        "feature. While the spell persists, you can move its area of Darkness to a "
        "space within 60 feet of yourself at the start of each of your turns.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nobody casts a spell, and the field has no lasting area: casting Darkness for "
        "a Focus Point (#117 PLACED)",
        "no square is dark, for its caster to see in where others do not: sight within "
        "the area (#39 LIGHT)",
        "the field has no lasting area to move: its move at the start of a turn "
        "(PLACED)",
    )
    EXPECTATION = "Darkness: a trial has none"
