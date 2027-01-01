"""Monk's Focus (XPHB 101): "Your Monk level determines the number of points you have,
as shown in the Focus Points column of the Monk Features table. When you expend a Focus
Point, it is unavailable until you finish a Short or Long Rest, at the end of which you
regain all your expended points. The save DC equals 8 plus your Wisdom modifier and
Proficiency Bonus."

The column is the level itself, from 2 on.
"""

import pytest

from dndsim.features.classes.monk.focus import focus_dc, has_point, spend_point
from dndsim.features.classes.monk.monks_focus import MonksFocus
from dndsim.rules.enums import RecoveryTrigger
from monk_fixtures import MONK_TABLES, fight, monk, points


@pytest.mark.parametrize(("level", "most"), [(2, 2), (5, 5), (12, 12)])
def test_the_points_are_the_column_s(level: int, most: int) -> None:
    hero = monk(level=level)
    hero.attach(MonksFocus(hero, tables=MONK_TABLES))
    # The Focus Points column.
    assert points(hero) == most


@pytest.mark.parametrize(
    "rest", [RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST]
)
def test_they_run_out_and_a_rest_brings_all_back(rest: RecoveryTrigger) -> None:
    _, hero, _ = fight()
    for _ in range(5):
        spend_point(hero)
    # 5 - 5.
    assert points(hero) == 0
    assert not has_point(hero)
    hero.resources.recover(rest)
    # All five.
    assert points(hero) == 5


@pytest.mark.parametrize(
    ("level", "wisdom", "dc"),
    [
        (5, 14, 13),  # 8 + 2 + 3
        (5, 18, 15),  # 8 + 4 + 3
        (9, 14, 14),  # 8 + 2 + 4
    ],
)
def test_the_save_dc(level: int, wisdom: int, dc: int) -> None:
    assert focus_dc(monk(level=level, wisdom=wisdom)) == dc
