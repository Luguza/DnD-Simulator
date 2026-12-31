"""Psionic Power (XPHB 135): "The Soulknife Energy Dice table shows the number of these
dice you have when you reach certain Rogue levels, and the table shows the die size.
[...] You regain one of your expended Psionic Energy Dice when you finish a Short
Rest, and you regain all of them when you finish a Long Rest."

The table: level 3, four d6; 5, six d8; 9, eight d8; 11, eight d10.
"""

import pytest

from dndsim.core.dice import Dice
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY, PsionicPower
from dndsim.rules.enums import RecoveryTrigger
from soulknife_fixtures import SOULKNIFE_TABLES, dice, fight, soulknife


@pytest.mark.parametrize(
    ("level", "number", "sides"),
    # The rows for 3, 5, 9 and 11, each good until the next.
    [(3, 4, 6), (4, 4, 6), (5, 6, 8), (8, 6, 8), (9, 8, 8), (11, 8, 10), (12, 8, 10)],
)
def test_the_dice_of_each_level(level: int, number: int, sides: int) -> None:
    hero = soulknife(level=level)
    hero.attach(PsionicPower(hero, tables=SOULKNIFE_TABLES))
    pool = hero.resources[ENERGY]
    assert (pool.current, pool.spec.die) == (number, Dice(1, sides))


@pytest.mark.parametrize(
    ("rest", "left"),
    # 6 - 4 = 2; one more, and all 6.
    [(RecoveryTrigger.SHORT_REST, 3), (RecoveryTrigger.LONG_REST, 6)],
)
def test_a_rest(rest: RecoveryTrigger, left: int) -> None:
    _, hero, _ = fight()
    hero.resources.spend(ENERGY, 4)
    hero.resources.recover(rest)
    assert dice(hero) == left


def test_none_is_left_when_all_are_expended() -> None:
    _, hero, _ = fight()
    hero.resources.spend(ENERGY, 6)
    assert not hero.resources.can_spend(ENERGY)
