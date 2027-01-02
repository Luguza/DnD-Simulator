"""Blind Fighting, a Fighting Style feat (XPHB 209)."""

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables

__all__ = ["BlindFighting"]


class BlindFighting(Feature):
    """Blindsight, a sense its owner always has."""

    __slots__ = ()

    ID = "feat.blind_fighting"
    SOURCE_REF = ("XPHB 209", "You have Blindsight with a range of 10 feet.")
    # No profile: no key says what a creature sees.
    EXPECTATION = "Sight: everybody in a trial can see everybody"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.blindsight_ft = max(owner.blindsight_ft, 10)
