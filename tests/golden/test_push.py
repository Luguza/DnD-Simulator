"""Push (XPHB 214): "If you hit a creature with this weapon, you can push the
creature up to 10 feet straight away from yourself if it is Large or smaller."

The hero has Strength 16: a greatclub at +6 against AC 15, so an 8 misses and a 9
hits, for 1d8 + 3. The foe stands 5 feet away.
"""

import pytest
from mastery_fixtures import HERO, fighter, give, seated

from dndsim.creatures.creature import Creature
from dndsim.features.mastery.push import PushMastery
from dndsim.rules.enums import Size
from golden_harness import Strike
from weapon_fixtures import GREATCLUB


def pair(
    size: Size = Size.MEDIUM,
    *,
    masters: bool = True,
    declines: bool = False,
    feet: int | None = None,
) -> tuple[Creature, Creature]:
    hero = fighter("Hero", GREATCLUB, seat=HERO, strength=16, masters=masters)
    foe = fighter("Foe", cell=1, size=size)
    chosen = {} if feet is None else {"feet": feet}
    give(hero, seated([hero], [foe]), PushMastery, declines=declines, **chosen)
    return hero, foe


@pytest.mark.parametrize(("feet", "away"), [(None, 15), (5, 10), (30, 15)])
def test_a_hit_pushes_as_far_as_chosen_and_10_feet_at_most(
    strike: Strike, feet: int | None, away: int
) -> None:
    hero, foe = pair(feet=feet)
    # 5 + 3 = 8; from 5 feet away, 10 more, 5 more, and 10 more of the 30.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert hero.distance_to(foe) == away


@pytest.mark.parametrize(("size", "away"), [(Size.LARGE, 15), (Size.HUGE, 5)])
def test_a_creature_larger_than_large_stays(
    strike: Strike, size: Size, away: int
) -> None:
    hero, foe = pair(size)
    # 5 + 10 = 15, or 5 still.
    strike(hero, foe, [9, 5])
    assert hero.distance_to(foe) == away


def test_no_push_on_a_miss_unmastered_or_not_wanted(strike: Strike) -> None:
    # 8 + 6 = 14 misses, and the others hit; all still stand 5 feet apart.
    hero, foe = pair()
    strike(hero, foe, [8])
    assert hero.distance_to(foe) == 5
    for hero, foe in (pair(masters=False), pair(declines=True), pair(feet=0)):
        strike(hero, foe, [9, 5])
        assert hero.distance_to(foe) == 5
