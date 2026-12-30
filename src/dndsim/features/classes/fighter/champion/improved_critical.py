"""Improved Critical (XPHB 96)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation

__all__ = ["ImprovedCritical"]


class ImprovedCritical(Feature):
    """Critical Hits on 19 and 20."""

    __slots__ = ()

    ID = "fighter.champion.improved_critical"
    CLASS = "Fighter"
    SUBCLASS = "Champion"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 96",
        "Your attack rolls with weapons and Unarmed Strikes can score a Critical Hit "
        "on a roll of 19 or 20 on the d20.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "a spell's attack roll without a weapon scores one on a 19 as well: the "
        "threshold is the creature's, whatever it attacks with (CRIT-WEAPON)",
    )
    BUFF_PROFILE = Perturbation(crit_range=19)
    EXPECTATION = {
        "crit": 2 / 20,
        # The trial's greatsword rolls its 2d6 again on one d20 more.
        "dealt": 7 / 20,
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.crit_threshold = min(owner.crit_threshold, 19)
