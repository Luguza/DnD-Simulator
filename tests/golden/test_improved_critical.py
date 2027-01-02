"""Improved Critical (XPHB 96): "Your attack rolls with weapons and Unarmed Strikes can
score a Critical Hit on a roll of 19 or 20 on the d20."

The Fighter has Strength 18 (+4) and proficiency +3: a greatsword at +7 for 2d6 + 4.
"""

import pytest

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.fighter.champion.improved_critical import (
    ImprovedCritical,
)
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from interaction_fixtures import dummy, fighter


def champion(*, has: bool = True) -> Creature:
    hero = fighter()
    if has:
        hero.attach(ImprovedCritical(hero))
    return hero


@pytest.mark.parametrize("natural", [19, 20])
def test_a_19_is_a_critical_hit(strike: Strike, natural: int) -> None:
    struck = strike(champion(), dummy(), [natural, 1, 2, 3, 4])
    # Four d6, and the 4 once: 1 + 2 + 3 + 4 + 4 = 14.
    assert (struck.outcome, struck.damage_dealt) == (Outcome.CRITICAL_HIT, 14)


@pytest.mark.parametrize(("has", "natural"), [(True, 18), (False, 19)])
def test_not_on_an_18_nor_without_it(strike: Strike, has: bool, natural: int) -> None:
    struck = strike(champion(has=has), dummy(), [natural, 1, 2])
    # Two d6: 1 + 2 + 4 = 7.
    assert (struck.outcome, struck.damage_dealt) == (Outcome.HIT, 7)


@pytest.mark.parametrize(
    ("natural", "faces", "dealt"), [(19, (), 0), (20, (1, 2, 3, 4), 14)]
)
def test_a_19_still_has_to_hit(
    strike: Strike, natural: int, faces: tuple[int, ...], dealt: int
) -> None:
    # 19 + 7 = 26 misses AC 27, which only the 20 hits.
    struck = strike(champion(), dummy(ac=27), [natural, *faces])
    assert struck.damage_dealt == dealt


def test_an_unarmed_strike_too(strike: Strike) -> None:
    struck = strike(champion(), dummy(), [19], weapon=UNARMED_STRIKE)
    # 1 + 4 = 5, with no die to double.
    assert (struck.outcome, struck.damage_dealt) == (Outcome.CRITICAL_HIT, 5)


def test_the_profile_is_the_critical_range() -> None:
    # From 19.
    assert ImprovedCritical.BUFF_PROFILE is not None
    assert ImprovedCritical.BUFF_PROFILE.of(
        ImprovedCritical(fighter())
    ) == Perturbation(crit_range=19)
