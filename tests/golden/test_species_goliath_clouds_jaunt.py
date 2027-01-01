"""Cloud's Jaunt (XPHB 192): "As a Bonus Action, you magically teleport up to 30 feet to
an unoccupied space you can see", as often as the Proficiency Bonus between Long Rests.

The Goliath is level 5, with three uses, at `Cell(0, 0)` with a Speed of 30 feet. A
square is 5 feet, so it goes up to 6 of them.
"""

from collections.abc import Sequence
from typing import Any

import pytest
from gate_fixtures import Watch, arm, hero_of, takes
from mastery_fixtures import HERO, at

from dndsim.apl.apl import Entry
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.grappled import Grappled
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.species.goliath.clouds_jaunt import CloudsJaunt
from dndsim.features.species.goliath.giant_ancestry import GiantAncestry
from dndsim.rules.enums import ActionCost, Size
from monk_fixtures import one


def fight(*foes: Creature, opaque: Sequence[Cell] = ()) -> tuple[World, Creature]:
    hero = hero_of(5)
    world = World(opaque=frozenset(opaque))
    world.seat(hero, "heroes")
    for foe in foes:
        world.seat(foe, "foes")
    at(world, 1, HERO)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero


def jaunt(world: World, hero: Creature, **chosen: Any) -> bool:
    entry = Entry(CloudsJaunt.ID, with_=tuple(chosen.items()), move="hold")
    if GiantAncestry.ID not in hero.resources:
        policy = arm(hero, world, [entry], GiantAncestry, CloudsJaunt)
    else:
        policy = arm(hero, world, [entry], CloudsJaunt)
    return takes(world, hero, policy) is not None


def uses(hero: Creature) -> int:
    return hero.resources[GiantAncestry.ID].current


def foe_at(x: int, y: int = 0, name: str = "Foe", **more: Any) -> Creature:
    return one(name, cell=Cell(x, y), **more)


def test_beside_the_nearest_foe_past_what_stands_between() -> None:
    near, guard = foe_at(5), foe_at(-1, name="Guard")
    world, hero = fight(near, guard)
    watch = Watch(guard)
    guard.attach(watch)
    assert jaunt(world, hero, of="farthest of enemies")
    # 25 feet off: the near side, 20 feet away, is the nearest of the spaces by it.
    assert hero.position.x == 4
    assert hero.distance_to(near) == 5
    # It walks nowhere: nobody may answer, and all its 30 feet are left.
    assert (watch.offers, hero.economy.movement_ft, uses(hero)) == (0, 30, 2)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_no_farther_than_30_feet() -> None:
    far = foe_at(20)
    world, hero = fight(far)
    jaunt(world, hero)
    # 100 feet off, less 30.
    assert hero.distance_to(far) == 70


def test_away_from_a_foe() -> None:
    near = foe_at(1)
    world, hero = fight(near)
    jaunt(world, hero, way="away")
    # 5 + 30 feet.
    assert hero.distance_to(near) == 35


def test_beside_a_larger_foe() -> None:
    large = foe_at(5, size=Size.LARGE)
    world, hero = fight(large)
    jaunt(world, hero)
    # Its near side is at 5, so the space beside it at 4.
    assert (hero.position.x, hero.distance_to(large)) == (4, 5)


def test_not_into_a_wall_nor_past_what_it_hides() -> None:
    wall = [Cell(3, y) for y in range(-12, 13)]
    far = foe_at(10)
    world, hero = fight(far, opaque=wall)
    jaunt(world, hero)
    # The wall is 3 squares east.
    assert hero.position.x == 2


def test_with_nothing_better_no_use_is_expended() -> None:
    world, hero = fight(foe_at(1))
    # Beside the foe already, and three uses still.
    assert jaunt(world, hero)
    assert (hero.position, uses(hero)) == (Cell(0, 0), 3)


def test_out_of_a_hold() -> None:
    foe = foe_at(1)
    world, hero = fight(foe)
    hero.effects.apply(Grappled(hero, caster=foe))
    jaunt(world, hero, way="away")
    # A teleport asks for no Speed: 5 + 30 feet.
    assert hero.distance_to(foe) == 35


@pytest.mark.parametrize("sense", [0, 10])
def test_blinded_it_sees_as_far_as_blindsight_shows(sense: int) -> None:
    foe = foe_at(8)
    world, hero = fight(foe)
    hero.effects.apply(Blinded(hero))
    hero.blindsight_ft = sense
    assert jaunt(world, hero) is (sense > 0)
    # 40 feet off, less what it sees.
    assert hero.distance_to(foe) == 40 - sense


def test_not_without_a_use() -> None:
    world, hero = fight(foe_at(8))
    hero.attach(GiantAncestry(hero))
    hero.resources.spend(GiantAncestry.ID, 3)
    assert not jaunt(world, hero)
