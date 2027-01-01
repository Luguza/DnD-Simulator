"""Halfling Nimbleness (XPHB 193)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.rules.enums import MovementRule

__all__ = ["HalflingNimbleness", "Nimble"]


class Nimble(Effect):
    """Its owner walks through the spaces of larger creatures. That it may not stop
    in one is everybody's rule."""

    __slots__ = ()

    ID = "species.halfling.nimble"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 193",
        "You can move through the space of any creature that is a size larger than "
        "you, but you can't stop in the same space.",
    )
    MOVEMENT_RULES = frozenset({MovementRule.PASSES_LARGER})


class HalflingNimbleness(Feature):
    """Gives its owner `Nimble`."""

    __slots__ = ()

    ID = "species.halfling.halfling_nimbleness"
    SOURCE_REF = Nimble.SOURCE_REF
    # No profile: no key is a walk.
    EXPECTATION = "Movement: nobody walks in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.effects.apply(Nimble(owner))
