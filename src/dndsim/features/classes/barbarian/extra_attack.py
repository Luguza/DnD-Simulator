"""Extra Attack, the Barbarian's (XPHB 53)."""

from typing import Any, ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation

__all__ = ["ExtraAttack"]


class ExtraAttack(Feature):
    """Two attacks in the Attack action."""

    __slots__ = ()

    ID = "barbarian.extra_attack"
    CLASS = "Barbarian"
    LEVEL = 5
    SOURCE_REF = (
        "XPHB 53",
        "You can attack twice instead of once whenever you take the Attack action on "
        "your turn.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "an Attack action on another creature's turn would be two attacks as well: "
        "no Command takes one there",
    )
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # The trial's greatsword once more: 2d6, and another 2d6 on a Critical Hit.
        "dealt": lambda at: _hit(at) * (7 + at.strength) + 7 / 20,
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.economy.allow_attacks(2)


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
