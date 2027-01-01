"""Extra Attack, the Monk's (XPHB 103)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation

__all__ = ["ExtraAttack"]


class ExtraAttack(Feature):
    """Two attacks in the Attack action."""

    __slots__ = ()

    ID = "monk.extra_attack"
    CLASS = "Monk"
    LEVEL = 5
    SOURCE_REF = (
        "XPHB 103",
        "You can attack twice instead of once whenever you take the Attack action on "
        "your turn.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "an Attack action on another creature's turn would be two attacks as well: "
        "no Command takes one there",
    )
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # The trial's Shortsword once more: 1d6, and another on a Critical Hit.
        "dealt": lambda at: (
            (21 - at.target_ac + at.dexterity + at.proficiency)
            / 20
            * (3.5 + at.dexterity)
            + 3.5 / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.economy.allow_attacks(2)
