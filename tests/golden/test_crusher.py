"""Crusher (XPHB 203): "Push. Once per turn, when you hit a creature with an attack
that deals Bludgeoning damage, you can move it 5 feet to an unoccupied space if the
target is no more than one size larger than you. Enhanced Critical. When you score a
Critical Hit that deals Bludgeoning damage to a creature, attack rolls against that
creature have Advantage until the start of your next turn."

The hero has Strength 16: a quarterstaff at +6 against AC 15, so an 8 misses and a 9
hits, for 1d6 + 3. The foe stands 5 feet away, between it and its friend, who has
Strength 10: a longsword at +3.
"""

import pytest
from mastery_fixtures import HERO, LATER, at, fighter, give, seated

from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.crushed import Crushed
from dndsim.features.feats.crusher import Crusher
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import DamageRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import DamageType, Size
from golden_harness import Strike
from weapon_fixtures import LONGSWORD, QUARTERSTAFF


class Hammering(HookSource):
    """1d4 Bludgeoning on each of its owner's hits, added after `on_hit`."""

    ID = "test.hammering"

    @hook("on_damage_roll")
    def hammer(self, ctx: DamageRollContext) -> R:
        ctx.damage.add(dice="1d4", damage_type=DamageType.BLUDGEONING)
        return R.APPLIED


def field(
    weapon: Weapon = QUARTERSTAFF,
    *,
    size: Size = Size.MEDIUM,
    declines: bool = False,
    strength: int = 16,
) -> tuple[World, Creature, Creature, Creature]:
    hero = fighter("Hero", weapon, seat=HERO, strength=strength)
    friend = fighter("Friend", LONGSWORD, seat=LATER, cell=4)
    foe = fighter("Foe", cell=1, size=size)
    world = seated([hero, friend], [foe])
    give(hero, world, Crusher, declines=declines)
    return world, hero, friend, foe


def test_a_hit_moves_the_target_once_a_turn(strike: Strike) -> None:
    world, hero, _, foe = field()
    # 4 + 3 = 7, and from 5 feet away to 10.
    assert strike(hero, foe, [9, 4]).damage_dealt == 7
    assert hero.distance_to(foe) == 10
    foe.position = type(foe.position)(1, 0)
    strike(hero, foe, [9, 4])
    assert hero.distance_to(foe) == 5
    # On the next turn, whoever's, again: 10.
    at(world, 1, LATER)
    strike(hero, foe, [9, 4])
    assert hero.distance_to(foe) == 10


@pytest.mark.parametrize(("size", "away"), [(Size.LARGE, 10), (Size.HUGE, 5)])
def test_a_creature_two_sizes_larger_stays(
    strike: Strike, size: Size, away: int
) -> None:
    # 5 + 5 = 10 for one size larger, or 5 still.
    _, hero, friend, foe = field(size=size)
    friend.position = type(friend.position)(9, 0)
    strike(hero, foe, [9, 4])
    assert hero.distance_to(foe) == away


def test_no_push_on_a_miss_unasked_or_without_bludgeoning_damage(
    strike: Strike,
) -> None:
    # 8 + 6 = 14 misses, and the others hit; all still stand 5 feet apart.
    _, hero, _, foe = field()
    strike(hero, foe, [8])
    assert hero.distance_to(foe) == 5
    for _, hero, _, foe in (field(declines=True), field(LONGSWORD)):
        strike(hero, foe, [9, 4])
        assert hero.distance_to(foe) == 5


def test_bludgeoning_damage_added_to_another_weapon_s_counts(strike: Strike) -> None:
    _, hero, _, foe = field(LONGSWORD)
    hero.attach(Hammering(hero))
    # 4 + 3 = 7 Slashing and 2 Bludgeoning; from 5 feet away to 10.
    assert strike(hero, foe, [9, 4, 2]).damage_dealt == 9
    assert hero.distance_to(foe) == 10


def test_a_hit_that_comes_to_nothing_still_deals_bludgeoning(strike: Strike) -> None:
    _, hero, _, foe = field(strength=8)
    # -1 + 3 = 2 to hit: 13 + 2 = 15. The 1 on the d6 is 1 - 1 = 0, and the foe is
    # moved from 5 feet away to 10.
    assert strike(hero, foe, [13, 1]).damage_dealt == 0
    assert hero.distance_to(foe) == 10


def test_a_critical_hit_gives_everyone_advantage_until_the_next_turn(
    strike: Strike,
) -> None:
    world, hero, friend, foe = field(declines=True)
    # 2d6 + 3 is 4 + 5 + 3 = 12, and the feat adds no damage.
    struck = strike(hero, foe, [20, 4, 5])
    assert struck.damage_dealt == 12
    # The hero's own next attack too: two d20s, of which 9 hits, for 4 + 3 = 7.
    assert strike(hero, foe, [2, 9, 4]).damage_dealt == 7
    at(world, 1, LATER)
    friend.position = type(friend.position)(2, 0)
    # The friend's 12 + 3 = 15 hits and its 2 does not: 1d8 alone, 6.
    assert strike(friend, foe, [2, 12, 6]).damage_dealt == 6
    at(world, 1, LATER, TurnPhase.END)
    assert any(isinstance(effect, Crushed) for effect in foe.effects)
    at(world, 2, HERO)
    assert not any(isinstance(effect, Crushed) for effect in foe.effects)
    assert strike(hero, foe, [9, 4]).damage_dealt == 7


def test_no_advantage_from_a_plain_hit_or_another_damage_type(strike: Strike) -> None:
    for weapon, faces in ((QUARTERSTAFF, [9, 4]), (LONGSWORD, [20, 4, 5])):
        _, hero, _, foe = field(weapon, declines=True)
        strike(hero, foe, faces)
        assert not list(foe.effects)


def test_the_profile_is_advantage_against_the_target() -> None:
    _, hero, _, _ = field()
    assert Crusher.DEBUFF_PROFILE is not None
    assert Crusher.DEBUFF_PROFILE.of(Crusher(hero)) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
