"""Otherworldly Presence (XPHB 197)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["OtherworldlyPresence"]


class OtherworldlyPresence(Feature):
    """A cantrip, where nobody casts a spell."""

    __slots__ = ()

    ID = "species.tiefling.otherworldly_presence"
    SOURCE_REF = (
        "XPHB 197",
        "You know the Thaumaturgy cantrip. When you cast it with this trait, the spell "
        "uses the same spellcasting ability you use for your Fiendish Legacy Trait.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nobody casts a spell: the Thaumaturgy cantrip from level 1, with the ability "
        "of Fiendish Legacy (#117)",
    )
    EXPECTATION = "A cantrip that deals no damage: nobody casts it in a trial"
