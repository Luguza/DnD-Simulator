"""Unarmed Fighting (XPHB 210): "you can deal Bludgeoning damage equal to 1d6 plus
your Strength modifier instead of the normal damage of an Unarmed Strike. If you
aren't holding any weapons or a Shield when you make the attack roll, the d6 becomes a
d8. At the start of each of your turns, you can deal 1d4 Bludgeoning damage to one
creature Grappled by you."

The hero has Strength 16: +6 against AC 15, so a 9 hits, and the normal damage of its
Unarmed Strike is 1 + 3. Everybody has 60 hit points.
"""

from collections.abc import Iterable, Sequence
from typing import Any

import pytest
from mastery_fixtures import HERO, fighter, give, seated

from dndsim.actions.base import Action
from dndsim.actions.unarmed import Grappling
from dndsim.conditions.grappled import Grappled
from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.feats.tavern_brawler import TavernBrawler
from dndsim.features.feats.unarmed_fighting import UnarmedFighting
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import Policy
from weapon_fixtures import LONGSWORD


class Waits:
    """A policy that ends its turn."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


def hero_with(*held: Weapon, shield: bool = False) -> tuple[Creature, Creature]:
    hero = fighter("Hero", *held, seat=HERO, strength=16)
    hero.shield = shield
    hero.attach(UnarmedFighting(hero))
    return hero, fighter("Foe", cell=1)


@pytest.mark.parametrize(
    ("held", "shield", "faces", "dealt"),
    [
        ((), False, [9, 8], 11),  # 1d8: 8 + 3
        ((), False, [20, 8, 7], 18),  # 2d8: 8 + 7, + 3
        ((LONGSWORD,), False, [9, 6], 9),  # 1d6: 6 + 3
        ((), True, [9, 6], 9),  # 1d6: 6 + 3
    ],
)
def test_an_unarmed_strike_deals_the_die(
    strike: Strike,
    held: tuple[Weapon, ...],
    shield: bool,
    faces: list[int],
    dealt: int,
) -> None:
    hero, foe = hero_with(*held, shield=shield)
    assert strike(hero, foe, faces, weapon=UNARMED_STRIKE).damage_dealt == dealt


@pytest.mark.parametrize(("held", "shield"), [((LONGSWORD,), False), ((), True)])
def test_the_die_is_a_d6_beside_a_weapon_or_a_shield(
    held: tuple[Weapon, ...], shield: bool
) -> None:
    hero, _ = hero_with(*held, shield=shield)
    # 1d6 for the normal 1.
    assert UnarmedFighting.BUFF_PROFILE.of(UnarmedFighting(hero)) == Perturbation(
        damage_per_hit=Amount(Dice(1, 6), -1)
    )


def test_the_profile_with_empty_hands() -> None:
    hero, _ = hero_with()
    # 1d8 for the normal 1.
    assert UnarmedFighting.BUFF_PROFILE.of(UnarmedFighting(hero)) == Perturbation(
        damage_per_hit=Amount(Dice(1, 8), -1)
    )


def test_a_weapon_deals_its_own(strike: Strike) -> None:
    hero, foe = hero_with(LONGSWORD)
    # 1 + 3 = 4.
    assert strike(hero, foe, [9, 1]).damage_dealt == 4


@pytest.mark.parametrize("first", [UnarmedFighting, TavernBrawler])
def test_of_two_feats_the_better_die_counts(
    strike: Strike, first: type[UnarmedFighting] | type[TavernBrawler]
) -> None:
    hero = fighter("Hero", seat=HERO, strength=16)
    foe = fighter("Foe", cell=1)
    for feat in sorted((UnarmedFighting, TavernBrawler), key=lambda f: f is not first):
        hero.attach(feat(hero))
    hero.dispatcher.bind(gate=Policy(allows=False))
    # 1d8, not Tavern Brawler's 1d4, and its 1 is rolled again: 7 + 3 = 10.
    assert strike(hero, foe, [9, 1, 7], weapon=UNARMED_STRIKE).damage_dealt == 10


# --- the start of the turn ----------------------------------------------------


def grapple(
    scripted_rng: ScriptedRngFactory,
    faces: Iterable[int],
    *,
    held: Iterable[int] = (0,),
    declines: bool = False,
    **chosen: Any,
) -> tuple[World, Creature, list[Creature]]:
    """The hero between two foes, grappling those numbered `held`; `faces` are
    the 1d4s."""
    hero = fighter("Hero", seat=HERO, strength=16)
    foes = [fighter("One", cell=1), fighter("Two", cell=-1)]
    world = seated([hero], foes, rng=scripted_rng(faces))
    give(hero, world, UnarmedFighting, declines=declines, **chosen)
    for foe in (foes[index] for index in held):
        foe.effects.apply(Grappled(foe, caster=hero))
        hero.effects.apply(Grappling(hero, target=foe, escape_dc=14))
    return world, hero, foes


def turn(
    scripted_rng: ScriptedRngFactory, world: World, one: Creature, number: int = 1
) -> None:
    take_turn(world, one, number, policy=Waits(), rng=scripted_rng([]))


def test_each_of_its_turns_hurts_the_one_it_grapples(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, two) = grapple(scripted_rng, [3, 4])
    turn(scripted_rng, world, hero)
    # 1d4 alone, no modifier: 60 - 3.
    assert (one.hp, two.hp) == (57, 60)
    turn(scripted_rng, world, one)
    # The foe's turn is not the hero's.
    assert one.hp == 57
    turn(scripted_rng, world, hero, 2)
    # 57 - 4.
    assert one.hp == 53


def test_one_creature_of_two(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, (one, two) = grapple(scripted_rng, [3], held=(0, 1))
    turn(scripted_rng, world, hero)
    # 60 - 3, and the other untouched.
    assert sorted((one.hp, two.hp)) == [57, 60]


@pytest.mark.parametrize("case", [{"held": ()}, {"declines": True}])
def test_nobody_grappled_or_not_wanted(
    scripted_rng: ScriptedRngFactory, case: dict[str, Any]
) -> None:
    world, hero, (one, two) = grapple(scripted_rng, [], **case)
    turn(scripted_rng, world, hero)
    # All 60 left.
    assert (one.hp, two.hp) == (60, 60)


def test_not_one_an_ally_grapples(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, (one, _) = grapple(scripted_rng, [], held=())
    ally = fighter("Ally", cell=2)
    world.seat(ally, "heroes")
    one.effects.apply(Grappled(one, caster=ally))
    ally.effects.apply(Grappling(ally, target=one, escape_dc=14))
    turn(scripted_rng, world, hero)
    # All 60 left.
    assert one.hp == 60
