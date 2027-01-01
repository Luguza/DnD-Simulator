"""Wholeness of Body (XPHB 107): "As a Bonus Action, you can roll your Martial Arts die.
You regain a number of Hit Points equal to the number rolled plus your Wisdom modifier
(minimum of 1 Hit Point regained). You can use this feature a number of times equal to
your Wisdom modifier (minimum of once), and you regain all expended uses when you finish
a Long Rest."

The Monk of `monk_fixtures.py` has a d8, +2 from Wisdom and 60 hit points.
"""

import pytest

from dndsim.features.classes.monk.open_hand.wholeness_of_body import WholenessOfBody
from dndsim.rules.enums import ActionCost, RecoveryTrigger
from monk_fixtures import fight, monk, points, take

ID = WholenessOfBody.ID


def test_the_die_and_wisdom_for_the_bonus_action() -> None:
    world, hero, _ = fight(WholenessOfBody)
    hero.hp = 20
    assert take(world, hero, ID, [5])
    # 20 + 5 + 2, and no Focus Point of the five.
    assert (hero.hp, points(hero)) == (27, 5)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


@pytest.mark.parametrize(
    ("wisdom", "uses", "hp"),
    [
        (14, 2, 26),  # 20 + 1 + 2 + 1 + 2
        (10, 1, 21),  # 20 + 1
        (6, 1, 21),  # 1 - 2 is no less than 1.
    ],
)
def test_as_many_uses_as_wisdom_until_a_long_rest(
    wisdom: int, uses: int, hp: int
) -> None:
    world, hero, _ = fight(WholenessOfBody, hero=monk(wisdom=wisdom))
    hero.hp = 20
    for _ in range(uses):
        assert take(world, hero, ID, [1])
        hero.economy.turn_started(hero.speed_ft)
    assert not take(world, hero, ID)
    assert hero.hp == hp
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not take(world, hero, ID)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert take(world, hero, ID, [1])


def test_not_when_nothing_is_missing() -> None:
    world, hero, _ = fight(WholenessOfBody)
    assert not take(world, hero, ID)
