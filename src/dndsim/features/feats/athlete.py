"""Athlete, a General feat (XPHB 202)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.rules.enums import MovementRule

__all__ = ["Athlete", "HopsUp"]


class HopsUp(Effect):
    """Its owner stands up from Prone for 5 feet of movement."""

    __slots__ = ()

    ID = "feat.hops_up"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 202",
        "When you have the Prone condition, you can right yourself with only 5 feet "
        "of movement.",
    )
    MOVEMENT_RULES = frozenset({MovementRule.STANDS_FOR_FIVE})


class Athlete(Feature):
    """Gives its owner `HopsUp`."""

    __slots__ = ()

    ID = "feat.athlete"
    SOURCE_REF = (
        "XPHB 202",
        "Climb Speed. You gain a Climb Speed equal to your Speed. Hop Up. When you "
        "have the Prone condition, you can right yourself with only 5 feet of "
        "movement. Jumping. You can make a running Long or High Jump after moving "
        "only 5 feet.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no square is climbed, and no creature has a Climb Speed: the one it gives "
        "(TERRAIN)",
        "nobody jumps on the field: the running start of Jumping (SPEED)",
    )
    # No profile: no key is the price of standing up.
    EXPECTATION = "Movement: nobody walks in a trial, nor pays to stand up"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.effects.apply(HopsUp(owner))
