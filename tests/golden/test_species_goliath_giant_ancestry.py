"""Giant Ancestry (XPHB 192): "you can use the chosen benefit a number of times equal
to your Proficiency Bonus, and you regain all expended uses when you finish a Long
Rest."

The Proficiency Bonus is +2 from level 1, +3 from 5 and +4 from 9 (XPHB 42).
"""

import pytest
from gate_fixtures import hero_of

from dndsim.features.species.goliath.giant_ancestry import (
    GiantAncestry,
    has_use,
    spend_use,
)
from dndsim.rules.enums import RecoveryTrigger


@pytest.mark.parametrize(
    ("level", "uses"), [(1, 2), (4, 2), (5, 3), (8, 3), (9, 4), (12, 4)]
)
def test_a_use_for_each_point_of_proficiency_until_a_long_rest(
    level: int, uses: int
) -> None:
    hero = hero_of(level)
    assert not has_use(hero)
    hero.attach(GiantAncestry(hero))
    # The bonus of the level, as above.
    assert hero.resources[GiantAncestry.ID].current == uses
    for _ in range(uses):
        assert has_use(hero)
        spend_use(hero)
    assert not has_use(hero)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not has_use(hero)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert hero.resources[GiantAncestry.ID].current == uses
