"""The paired pricing script, on runs too short to time."""

import pytest
from pair import HERE, compare


@pytest.mark.parametrize("provoking", [False, True])
def test_a_checkout_against_itself_is_the_same_fight(provoking: bool) -> None:
    result = compare(
        HERE, provoking=provoking, launches=2, pairs=1, encounters=1, profiled=2
    )
    assert result.here.fight == result.base.fight
    assert result.here.fight[0] == 60
    assert all(ratio > 0 for ratio in result.ratios)
