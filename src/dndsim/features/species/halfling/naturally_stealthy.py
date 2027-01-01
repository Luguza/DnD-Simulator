"""Naturally Stealthy (XPHB 193)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["NaturallyStealthy"]


class NaturallyStealthy(Feature):
    """Hiding behind a larger creature, where nobody hides."""

    __slots__ = ()

    ID = "species.halfling.naturally_stealthy"
    SOURCE_REF = (
        "XPHB 193",
        "You can take the Hide action even when you are obscured only by a creature "
        "that is at least one size larger than you.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no Command is the Hide action: taking it behind a larger creature (HIDE)",
    )
    EXPECTATION = "The Hide action: nobody takes it in a trial"
