"""Trance (XPHB 189)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["Trance"]


class Trance(Feature):
    """No sleep, and a short Long Rest."""

    __slots__ = ()

    ID = "species.elf.trance"
    SOURCE_REF = (
        "XPHB 189",
        "You don't need to sleep, and magic can't put you to sleep. You can finish a "
        "Long Rest in 4 hours if you spend those hours in a trancelike meditation, "
        "during which you retain consciousness.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no effect is magical sleep, for an `on_effect_applied` handler to refuse: "
        "magic can't put you to sleep (#96)",
        "a rest has no length, and nobody is attacked in one: no need of sleep, and a "
        "Long Rest in 4 hours spent awake (#96)",
    )
    EXPECTATION = "Sleep: nobody sleeps in a trial"
