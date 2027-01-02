"""Bonus Unarmed Strike (XPHB 101): "You can make an Unarmed Strike as a Bonus Action."

The Monk of `monk_fixtures.py`, without the other benefits of Martial Arts: +3 by
Strength, so a 12 hits AC 15, for 1 + 0; and a DC of 8 + 0 + 3 = 11, which the foe's
d20 alone is held to.
"""

import pytest

from dndsim.core.geometry import Cell
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.monk.bonus_unarmed_strike import BonusUnarmedStrike
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, Condition, Size
from monk_fixtures import MONK_TABLES, fight, monk, one, take

STRIKE = BonusUnarmedStrike.ID


def test_it_strikes_for_the_bonus_action_alone() -> None:
    world, hero, foe = fight(BonusUnarmedStrike)
    assert take(world, hero, STRIKE, [12])
    # 60 - 1.
    assert foe.hp == 59
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert not take(world, hero, STRIKE)


@pytest.mark.parametrize(("d20", "falls"), [(10, True), (11, False)])
def test_it_may_shove_prone(d20: int, falls: bool) -> None:
    world, hero, foe = fight(BonusUnarmedStrike)
    # A save against 11, and no damage.
    assert take(world, hero, STRIKE, [d20], option="shove_prone")
    assert foe.has_condition(Condition.PRONE) is falls
    assert foe.hp == 60


def test_it_may_push_or_grapple() -> None:
    world, hero, foe = fight(BonusUnarmedStrike)
    # 10 fails against 11: 5 feet east of 5.
    take(world, hero, STRIKE, [10], option="shove_push")
    assert foe.position == Cell(2, 0)
    world, hero, foe = fight(BonusUnarmedStrike)
    take(world, hero, STRIKE, [10], option="grapple")
    assert foe.has_condition(Condition.GRAPPLED)


def test_one_too_large_to_shove_is_struck() -> None:
    world, hero, foe = fight(BonusUnarmedStrike, foes=[one("Foe", size=Size.HUGE)])
    assert take(world, hero, STRIKE, [12], option="shove_prone")
    # 60 - 1.
    assert foe.hp == 59


def test_not_without_anybody_in_reach() -> None:
    world, hero, _ = fight(BonusUnarmedStrike, foes=[one("Foe", cell=Cell(2, 0))])
    assert not take(world, hero, STRIKE)


def test_an_attack_in_reach_rather_than_none_on_the_one_chosen() -> None:
    far = one("Far", cell=Cell(6, 0), hp=10)
    world, hero, foe = fight(BonusUnarmedStrike, foes=[one("Foe"), far])
    assert take(world, hero, STRIKE, [12], target="lowest_hp of enemies")
    # The one with 10 is 30 feet off: 60 - 1, and all 10 left.
    assert (foe.hp, far.hp) == (59, 10)


def test_the_profile() -> None:
    feature = BonusUnarmedStrike(monk(weapon=UNARMED_STRIKE), tables=MONK_TABLES)
    # One attack more.
    assert BonusUnarmedStrike.BUFF_PROFILE.of(feature) == Perturbation(extra_attacks=1)
