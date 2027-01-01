"""Unarmored Movement (XPHB 102): "Your speed increases by 10 feet while you aren't
wearing armor or wielding a Shield. This bonus increases when you reach certain Monk
levels, as shown on the Monk Features table."

The column is 10 feet from level 2, 15 from 6 and 20 from 10; the Monk has a Speed of
30 feet.
"""

import pytest

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED
from dndsim.features.classes.monk.unarmored_defense import UnarmoredDefense
from dndsim.features.classes.monk.unarmored_movement import UnarmoredMovement
from monk_fixtures import fight, monk
from weapon_fixtures import LEATHER_ARMOR, LONGSWORD


def swift(hero: Creature) -> Creature:
    return fight(UnarmoredDefense, UnarmoredMovement, hero=hero)[1]


@pytest.mark.parametrize(
    ("level", "speed"),
    [
        (2, 40),  # 30 + 10
        (5, 40),
        (6, 45),  # 30 + 15
        (9, 45),
        (10, 50),  # 30 + 20
        (12, 50),
    ],
)
def test_it_grows_with_the_level(level: int, speed: int) -> None:
    hero = swift(monk(level=level))
    assert hero.speed_ft == speed
    # What a turn's movement and a Dash are.
    assert hero.pace_ft == speed


def test_it_asks_nothing_of_the_weapon() -> None:
    # 30 + 10.
    assert swift(monk(weapon=LONGSWORD)).speed_ft == 40


def test_it_lapses_in_armor_and_with_a_shield() -> None:
    hero = swift(monk())
    hero.armour = LEATHER_ARMOR
    assert hero.speed_ft == 30
    hero.armour = UNARMOURED
    # 30 + 10 again.
    assert hero.speed_ft == 40
    hero.shield = True
    assert hero.speed_ft == 30
