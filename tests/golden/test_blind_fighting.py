"""Blind Fighting (XPHB 209): "You have Blindsight with a range of 10 feet."

The hero has Strength 16 and a handaxe: +6 against AC 15, for 1d6 + 3. Two d20s in
a script are a roll with Disadvantage, the lower counting.
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.conditions.blinded import Blinded
from dndsim.conditions.invisible import Invisible
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.feats.blind_fighting import BlindFighting
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from weapon_fixtures import HANDAXE


def fight(*, apart: int, feat: bool = True) -> tuple[World, Creature, Creature]:
    """The hero, and an Invisible foe `apart` squares away."""
    hero = fighter("Hero", HANDAXE, seat=HERO, strength=16)
    foe = fighter("Foe", cell=apart)
    if feat:
        hero.attach(BlindFighting(hero))
    world = seated([hero], [foe])
    foe.effects.apply(Invisible(foe))
    return world, hero, foe


@pytest.mark.parametrize("apart", [1, 2])
def test_an_invisible_foe_within_10_feet_is_seen(strike: Strike, apart: int) -> None:
    world, hero, foe = fight(apart=apart)
    # One d20: 9 + 6 = 15 hits, for 5 + 3 = 8.
    assert strike(hero, foe, [9, 5], world=world).damage_dealt == 8


@pytest.mark.parametrize(("apart", "feat"), [(3, True), (2, False)])
def test_beyond_10_feet_or_without_the_feat_it_is_not(
    strike: Strike, apart: int, feat: bool
) -> None:
    world, hero, foe = fight(apart=apart, feat=feat)
    # Two d20s, the lower counting: 8 + 6 = 14 misses.
    assert strike(hero, foe, [20, 8], world=world).outcome is Outcome.MISS


def test_a_blinded_owner_still_sees_within_10_feet() -> None:
    _, hero, foe = fight(apart=2)
    hero.effects.apply(Blinded(hero))
    assert hero.can_see(foe)
    _, hero, foe = fight(apart=3)
    hero.effects.apply(Blinded(hero))
    assert not hero.can_see(foe)


def test_a_longer_blindsight_stays() -> None:
    hero = fighter("Hero")
    hero.blindsight_ft = 30
    hero.attach(BlindFighting(hero))
    # The 30 feet it had, which 10 more would not lengthen.
    assert hero.blindsight_ft == 30
