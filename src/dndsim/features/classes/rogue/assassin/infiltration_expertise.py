"""Infiltration Expertise (XPHB 134)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature

__all__ = ["InfiltrationExpertise", "roves"]


class InfiltrationExpertise(Feature):
    """Roving Aim: `TakeAim` leaves the Speed of an owner of this as it is."""

    __slots__ = ()

    ID = "rogue.assassin.infiltration_expertise"
    CLASS = "Rogue"
    SUBCLASS = "Assassin"
    LEVEL = 9
    SOURCE_REF = (
        "XPHB 134",
        "You are expert at the following techniques that aid your infiltrations. "
        "Masterful Mimicry. You can unerringly mimic another person's speech, "
        "handwriting, or both if you have spent at least 1 hour studying them. "
        "Roving Aim. Your Speed isn't reduced to 0 by using Steady Aim.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nobody in a fight listens to a voice or reads a hand, nor is anybody "
        "studied for an hour before it: Masterful Mimicry (SOCIAL)",
    )
    # No profile of its own: Steady Aim's says what Speed is left.
    EXPECTATION = "Speed: nobody moves in a trial"


def roves(creature: Creature) -> bool:
    """Whether `creature` has Roving Aim."""
    sources = creature.dispatcher.sources()
    return any(isinstance(source, InfiltrationExpertise) for source in sources)
