"""Charger (XPHB 202): "Improved Dash. When you take the Dash action, your Speed
increases by 10 feet for that action. Charge Attack. If you move at least 10 feet in
a straight line toward a target immediately before hitting it with a melee attack roll
as part of the Attack action, choose one of the following effects: gain a 1d8 bonus to
the attack's damage roll, or push the target up to 10 feet away if it is no more than
one size larger than you. You can use this benefit only once on each of your turns."

The hero has Strength 16 and Speed 30: a longsword at +6 against AC 15, so an 8 misses
and a 9 hits, for 1d8 + 3. It starts 25 feet from the foe unless told otherwise.
"""

import pytest
from mastery_fixtures import FOES, HERO, at, fighter, give, seated

from dndsim.actions.attack import Attack
from dndsim.actions.dash import Dash
from dndsim.actions.dodge import Dodge
from dndsim.actions.move import Move
from dndsim.actions.unarmed import ShoveDown, UnarmedStrike
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.charger import Charger
from dndsim.features.mastery.nick import Nick, NickAttack
from dndsim.hooks.contexts import TurnContext
from dndsim.hooks.definitions import ON_TURN_START
from dndsim.rules.enums import ActionCost, Size
from golden_harness import ScriptedRngFactory, Strike
from weapon_fixtures import DAGGER, LONGSWORD, SHORTSWORD


def begin(world: World, hero: Creature, round_number: int = 1) -> None:
    """The start of the hero's turn."""
    at(world, round_number, HERO)
    hero.economy.turn_started(hero.speed_ft)
    hero.dispatch(ON_TURN_START, TurnContext(creature=hero, time=world.clock.now))


def field(
    away: int = 5,
    *,
    weapon: Weapon = LONGSWORD,
    off_hand: Weapon | None = None,
    size: Size = Size.MEDIUM,
    declines: bool = False,
    attacks: int = 1,
    **chosen: int,
) -> tuple[World, Creature, Creature]:
    """The foe `away` squares off, and the hero's turn begun."""
    hero = fighter("Hero", *filter(None, (weapon, off_hand)), seat=HERO, strength=16)
    foe = fighter("Foe", cell=away, size=size)
    world = seated([hero], [foe])
    give(hero, world, Charger, declines=declines, **chosen)
    hero.economy.allow_attacks(attacks)
    begin(world, hero)
    return world, hero, foe


def run(world: World, hero: Creature, foe: Creature, rng: ScriptedRngFactory) -> None:
    Move(hero, foe, world=world).execute(rng=rng([]))


def hits(
    world: World, hero: Creature, foe: Creature, rng: ScriptedRngFactory, *faces: int
) -> int:
    return Attack(hero, foe, world=world).execute(rng=rng(faces)).damage_dealt


def test_a_run_of_10_feet_adds_1d8(scripted_rng: ScriptedRngFactory) -> None:
    # Three squares off, two squares are run: 5 + 3 = 8 and 6 more.
    world, hero, foe = field(3)
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 9, 5, 6) == 14


def test_a_critical_hit_doubles_the_die(scripted_rng: ScriptedRngFactory) -> None:
    # 2d8 + 3 is 1 + 2 + 3 = 6, and the charge's 2d8 is 4 + 5 = 9.
    world, hero, foe = field()
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 20, 1, 2, 4, 5) == 15


def test_less_than_10_feet_adds_nothing(scripted_rng: ScriptedRngFactory) -> None:
    # One square is run: 5 + 3 = 8.
    world, hero, foe = field(2)
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8


def test_a_run_past_the_target_is_not_toward_it(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # From (1, 1) two squares on, past the foe at (2, 0) and 5 feet from it at each:
    # 5 + 3 = 8.
    world, hero, foe = field(2)
    hero.position = Cell(1, 1)
    begin(world, hero)
    other = fighter("Other", cell=4)
    other.position = Cell(4, 1)
    world.seat(other, "foes")
    run(world, hero, other, scripted_rng)
    assert hero.position.x == 3
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8


def test_what_was_run_on_the_turn_before_does_not_count(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # Four squares were run then, and none is now: 5 + 3 = 8.
    world, hero, foe = field()
    run(world, hero, foe, scripted_rng)
    begin(world, hero, 2)
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8


def test_only_the_attack_the_run_ends_in(scripted_rng: ScriptedRngFactory) -> None:
    # 8 + 6 = 14 misses, and the run is not immediately before the next: 5 + 3 = 8.
    world, hero, foe = field(attacks=2)
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 8) == 0
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8


def test_not_after_a_shove_or_another_action(scripted_rng: ScriptedRngFactory) -> None:
    # The run is not immediately before the hit: 5 + 3 = 8 each time.
    world, hero, foe = field(attacks=2)
    run(world, hero, foe, scripted_rng)
    ShoveDown(hero, foe, world=world).execute(rng=scripted_rng([20]))
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8
    world, hero, foe = field()
    hero.economy.grant(ActionCost.ACTION)
    run(world, hero, foe, scripted_rng)
    Dodge(hero).execute(rng=scripted_rng([]))
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8


def test_every_attack_of_the_action_may_end_the_run(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # An Unarmed Strike opens the action: 1 + 3 = 4, and 6 more.
    world, hero, foe = field()
    run(world, hero, foe, scripted_rng)
    struck = UnarmedStrike(hero, foe, world=world).execute(rng=scripted_rng([9, 6]))
    assert struck.damage_dealt == 10
    # The run is made between two attacks, with one left. That one: 1d6, 4 + 3 = 7,
    # and 6. Nick's, without the modifier: 1d4, 2, and 6. After a Shove, 7.
    for ends, dealt in (("attack", 13), ("nick", 8), ("shove", 7)):
        world, hero, foe = field(weapon=SHORTSWORD, off_hand=DAGGER, attacks=2)
        hero.attach(Nick(hero))
        if ends == "shove":
            hero.economy.allow_attacks(3)
        near = fighter("Near", hp=1)
        near.position = Cell(0, 1)
        world.seat(near, "foes")
        # 1 + 3 = 4 kills it.
        assert hits(world, hero, near, scripted_rng, 9, 1) == 4
        run(world, hero, foe, scripted_rng)
        if ends == "nick":
            nick = NickAttack(hero, foe, weapon=DAGGER, world=world)
            struck = nick.execute(rng=scripted_rng([9, 2, 6]))
            assert struck.damage_dealt == dealt
            continue
        if ends == "shove":
            ShoveDown(hero, foe, world=world).execute(rng=scripted_rng([20]))
        faces = (9, 4) if ends == "shove" else (9, 4, 6)
        assert hits(world, hero, foe, scripted_rng, *faces) == dealt


def test_once_on_each_of_the_owner_s_turns(scripted_rng: ScriptedRngFactory) -> None:
    # 5 + 3 and 6 is 14. A second run at another creature that turn adds nothing, 8,
    # and one on the next turn does: 14.
    world, hero, foe = field(3, attacks=2)
    other = fighter("Other", cell=2)
    other.position = Cell(2, -6)
    world.seat(other, "foes")
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 9, 5, 6) == 14
    run(world, hero, other, scripted_rng)
    assert hits(world, hero, other, scripted_rng, 9, 5) == 8
    begin(world, hero, 2)
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 9, 5, 6) == 14


def test_not_on_another_s_turn_nor_unasked(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    # 5 + 3 = 8 with either.
    world, hero, foe = field()
    run(world, hero, foe, scripted_rng)
    at(world, 1, FOES)
    assert strike(hero, foe, [9, 5], attack_action=True).damage_dealt == 8
    world, hero, foe = field(declines=True)
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8


def test_only_a_melee_attack_of_the_attack_action(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    # The longsword outside the Attack action: 5 + 3 = 8.
    world, hero, foe = field()
    run(world, hero, foe, scripted_rng)
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    # Five squares toward the foe, a dagger thrown the 10 feet left: 3 + 3 = 6.
    world, hero, foe = field(6, weapon=DAGGER)
    foe.position = Cell(7, 0)
    near = fighter("Near", cell=6)
    world.seat(near, "foes")
    run(world, hero, near, scripted_rng)
    world.leave(near)
    assert hero.distance_to(foe) == 10
    assert hits(world, hero, foe, scripted_rng, 9, 3) == 6


@pytest.mark.parametrize(("push", "away"), [(5, 10), (10, 15), (30, 15)])
def test_a_push_instead_of_the_die(
    scripted_rng: ScriptedRngFactory, push: int, away: int
) -> None:
    # 5 + 3 = 8 and no 1d8; from 5 feet away, 5 more, 10 more, and 10 of the 30.
    world, hero, foe = field(push=push)
    run(world, hero, foe, scripted_rng)
    assert hits(world, hero, foe, scripted_rng, 9, 5) == 8
    assert hero.distance_to(foe) == away


@pytest.mark.parametrize(("size", "away"), [(Size.LARGE, 15), (Size.HUGE, 5)])
def test_no_push_of_a_creature_two_sizes_larger(
    scripted_rng: ScriptedRngFactory, size: Size, away: int
) -> None:
    # 5 + 10 = 15 for one size larger, or 5 still.
    world, hero, foe = field(size=size, push=10)
    run(world, hero, foe, scripted_rng)
    hits(world, hero, foe, scripted_rng, 9, 5)
    assert hero.distance_to(foe) == away


def test_a_dash_is_10_feet_longer(scripted_rng: ScriptedRngFactory) -> None:
    # 30 of the turn's own, and 30 + 10 of the Dash; a Dodge adds none.
    _, hero, _ = field()
    Dash(hero).execute(rng=scripted_rng([]))
    assert hero.economy.movement_ft == 70
    hero.economy.grant(ActionCost.ACTION)
    Dodge(hero).execute(rng=scripted_rng([]))
    assert hero.economy.movement_ft == 70
