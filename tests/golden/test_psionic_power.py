"""Psionic Power (XPHB 98): "The Psi Warrior Energy Dice table shows the die size and
number of these dice you have when you reach certain Fighter levels. [...] You regain
one of your expended Psionic Energy Dice when you finish a Short Rest, and you regain
all of them when you finish a Long Rest."
"""

import pytest
from psi_fixtures import dice, psi

from dndsim.core.dice import Dice
from dndsim.features.classes.fighter.psi_warrior.psionic_power import (
    ENERGY,
    PsionicPower,
)
from dndsim.rules.enums import RecoveryTrigger
from interaction_fixtures import TABLES


@pytest.mark.parametrize(
    ("level", "number", "sides"),
    # The table's rows, each until the next: 3 D6 4, 5 D8 6, 9 D8 8, 11 D10 8.
    [(3, 4, 6), (4, 4, 6), (5, 6, 8), (8, 6, 8), (9, 8, 8), (10, 8, 8), (11, 8, 10)],
)
def test_the_dice_are_the_table_s(level: int, number: int, sides: int) -> None:
    hero = psi(level=level)
    hero.attach(PsionicPower(hero, tables=TABLES))
    assert dice(hero) == number
    assert hero.resources[ENERGY].spec.die == Dice(1, sides)


def test_a_short_rest_gives_back_one_and_a_long_rest_all() -> None:
    hero = psi()
    hero.attach(PsionicPower(hero, tables=TABLES))
    hero.resources.spend(ENERGY, 5)
    # Six at level 5: 6 - 5 = 1, then 1 + 1 = 2, then all 6.
    assert dice(hero) == 1
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert dice(hero) == 2
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert dice(hero) == 6
