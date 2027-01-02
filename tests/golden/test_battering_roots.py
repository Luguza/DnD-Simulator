"""Battering Roots (XPHB 56): "During your turn, your reach is 10 feet greater with any
Melee weapon that has the Heavy or Versatile property, as tendrils of the World Tree
extend from you. When you hit with such a weapon on your turn, you can activate the
Push or Topple mastery property in addition to a different mastery property you're
using with that weapon."

The Barbarian is level 10 with Strength 16: +3 and +4 against AC 15, so a 7 misses and
an 8 hits. Topple's save (XPHB 214) is a Constitution one against 8 + 3 + 4 = 15, and
the foe's is the d20 alone. Push (XPHB 214) moves the foe 10 feet straight away. The
Barbarian has both mastery features, and has mastered the weapon it holds.
"""

from collections.abc import Callable, Sequence
from types import MappingProxyType
from typing import Any

import pytest
from mastery_fixtures import FOES, HERO, at

from dndsim.actions.base import Action
from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, StatBlock, Weapon
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.world_tree.battering_roots import (
    BatteringRoots,
)
from dndsim.features.mastery.push import PushMastery
from dndsim.features.mastery.topple import Topple
from dndsim.rules.enums import Ability, Condition, Outcome
from golden_harness import Strike
from interaction_fixtures import creature
from weapon_fixtures import (
    GREATCLUB,
    GREATSWORD,
    HALBERD,
    HEAVY_CROSSBOW,
    LONGSWORD,
    MAUL,
)


class During:
    """Does one thing in a turn, and takes no Command."""

    def __init__(self, act: Callable[[], None]) -> None:
        self.act = act

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        self.act()


def fight(
    weapon: Weapon,
    added: str | None,
    *saves: int,
    masters: bool = True,
    cell: int = 1,
) -> tuple[World, Creature, Creature]:
    """The Barbarian at the start of its turn, and the foe at `cell`. `added` is
    the property the policy activates, and `saves` the foe's d20s."""
    hero = Creature(
        name="Hero",
        stats=StatBlock(
            abilities=MappingProxyType(
                dict.fromkeys(Ability, 10) | {Ability.STRENGTH: 16}
            ),
            max_hp=60,
            level=10,
            mastered_weapons=frozenset({weapon.name} if masters else ()),
        ),
        position=Cell(0, 0),
        weapon=weapon,
        initiative=HERO,
    )
    foe = creature("Foe", cell=cell)
    foe.initiative = FOES
    world = World(rng=ScriptedRng(saves))
    world.seat(hero, "heroes")
    world.seat(foe, "foes")
    at(world, 1, HERO)
    features = (BatteringRoots, PushMastery, Topple)
    for feature in features:
        hero.attach(feature(hero))
    entries = [Entry(PushMastery.ID), Entry(Topple.ID)]
    if added is not None:
        entries.append(Entry(BatteringRoots.ID, with_=(("mastery", added),)))
    policy = Apl(
        entries,
        actions=[feature.ID for feature in features],
        params={feature.ID: feature.PARAMS for feature in features},
    )
    hero.dispatcher.bind(gate=policy.bind(hero, world))
    return world, hero, foe


def prone(one: Creature) -> bool:
    return one.has_condition(Condition.PRONE)


@pytest.mark.parametrize(
    ("weapon", "feet"),
    [(GREATSWORD, 15), (HALBERD, 20), (LONGSWORD, 15), (GREATCLUB, 5)],
)
def test_ten_feet_more_reach_on_its_own_turn(weapon: Weapon, feet: int) -> None:
    world, hero, foe = fight(weapon, None)
    seen: list[tuple[int, int]] = []

    def look() -> None:
        seen.append((hero.reach_with(weapon), hero.reach_with(UNARMED_STRIKE)))

    # Heavy or Versatile: 5 + 10 and a halberd's 10 + 10; a greatclub is neither,
    # and an Unarmed Strike is no weapon with either property.
    before = hero.reach_with(weapon)
    take_turn(world, hero, 1, policy=During(look), rng=ScriptedRng([]))
    assert seen == [(feet, 5)]
    # Over with the turn.
    assert hero.reach_with(weapon) == before
    take_turn(world, foe, 1, policy=During(look), rng=ScriptedRng([]))
    assert seen[1] == (before, 5)


def test_an_attack_from_15_feet(strike: Strike) -> None:
    world, hero, foe = fight(GREATSWORD, "push", cell=3)

    def attack() -> None:
        # 8 + 7 = 15 hits, for 4 + 5 + 3 = 12.
        assert strike(hero, foe, [8, 4, 5]).damage_dealt == 12

    take_turn(world, hero, 1, policy=During(attack), rng=ScriptedRng([]))
    # Pushed 10 feet from 15.
    assert hero.distance_to(foe) == 25
    with pytest.raises(ValueError, match="cannot reach"):
        strike(hero, foe, [])


@pytest.mark.parametrize(("save", "falls"), [(14, True), (15, False)])
def test_push_beside_a_maul_s_own_topple(
    strike: Strike, save: int, falls: bool
) -> None:
    _, hero, foe = fight(MAUL, "push", save)
    # 4 + 5 + 3 = 12; 10 feet more than 5; and 14 fails against 15.
    assert strike(hero, foe, [8, 4, 5]).damage_dealt == 12
    assert hero.distance_to(foe) == 15
    assert prone(foe) is falls


def test_topple_beside_a_greatsword_s_graze(strike: Strike) -> None:
    _, hero, foe = fight(GREATSWORD, "topple", 14)
    # 14 fails against 15; and nothing pushes it from where it stood, 5 feet away.
    strike(hero, foe, [8, 4, 5])
    assert prone(foe)
    assert hero.distance_to(foe) == 5


def test_a_critical_hit_uses_it_once(strike: Strike) -> None:
    _, hero, foe = fight(GREATSWORD, "topple", 14)
    # Four d6 and the 3: 1 + 2 + 3 + 4 + 3 = 13; one save.
    assert strike(hero, foe, [20, 1, 2, 3, 4]).damage_dealt == 13
    assert prone(foe)


def test_not_the_property_the_weapon_has(strike: Strike) -> None:
    # "a different mastery property": Topple once, and one save, which 15 makes.
    _, hero, foe = fight(MAUL, "topple", 15)
    strike(hero, foe, [8, 4, 5])
    assert not prone(foe)


def test_nothing_on_a_miss(strike: Strike) -> None:
    _, hero, foe = fight(GREATSWORD, "push")
    # 7 + 7 = 14 misses.
    assert strike(hero, foe, [7]).outcome is Outcome.MISS
    assert hero.distance_to(foe) == 5


@pytest.mark.parametrize("masters", [True, False])
def test_nothing_with_a_weapon_unmastered_or_not_wanted(
    strike: Strike, masters: bool
) -> None:
    _, hero, foe = fight(GREATSWORD, None if masters else "push", masters=masters)
    # 12 damage, and the foe still 5 feet away.
    assert strike(hero, foe, [8, 4, 5]).damage_dealt == 12
    assert hero.distance_to(foe) == 5


def test_nothing_with_a_weapon_neither_heavy_nor_versatile(strike: Strike) -> None:
    _, hero, foe = fight(GREATCLUB, "topple")
    # 5 + 3 = 8, and the greatclub's own push: 15 feet away and on its feet, with
    # no save rolled.
    assert strike(hero, foe, [8, 5]).damage_dealt == 8
    assert hero.distance_to(foe) == 15
    assert not prone(foe)


def test_nothing_with_a_ranged_weapon(strike: Strike) -> None:
    world, hero, foe = fight(HEAVY_CROSSBOW, "topple", cell=4)
    # Dexterity 10, and Heavy asks a Ranged weapon for 13: the 11 of 12 and 11,
    # 11 + 4 = 15 hits, for 6. The crossbow's own push, 10 feet from 20.
    assert strike(hero, foe, [12, 11, 6], world=world).damage_dealt == 6
    assert hero.distance_to(foe) == 30
    assert not prone(foe)


def test_nothing_on_another_s_turn(strike: Strike) -> None:
    world, hero, foe = fight(GREATSWORD, "push")
    at(world, 1, FOES)
    # An Opportunity Attack: 12 damage, and no push.
    assert strike(hero, foe, [8, 4, 5], opportunity=True).damage_dealt == 12
    assert hero.distance_to(foe) == 5
