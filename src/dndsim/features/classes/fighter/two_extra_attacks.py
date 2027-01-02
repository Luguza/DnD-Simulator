"""Two Extra Attacks (XPHB 92)."""

from typing import Any, ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation

__all__ = ["TwoExtraAttacks"]


class TwoExtraAttacks(Feature):
    """Three attacks in the Attack action, with Extra Attack or without it."""

    __slots__ = ()

    ID = "fighter.two_extra_attacks"
    CLASS = "Fighter"
    LEVEL = 11
    SOURCE_REF = (
        "XPHB 92",
        "You can attack three times instead of once whenever you take the Attack "
        "action on your turn.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "an Attack action on another creature's turn would be three attacks as well: "
        "no Command takes one there",
    )
    # One beyond those of Extra Attack, which a Fighter of its level has and which
    # declares the second.
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # Beside Extra Attack, the trial's greatsword once more: 2d6, and another
        # 2d6 on a Critical Hit.
        "dealt": lambda at: _hit(at) * (7 + at.strength) + 7 / 20,
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.economy.allow_attacks(3)


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
