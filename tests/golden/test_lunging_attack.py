"""Lunging Attack (XPHB 95, 93): "As a Bonus Action, you can expend one Superiority Die
and take the Dash action. If you move at least 5 feet in a straight line immediately
before hitting with a melee attack as part of the Attack action on this turn, you can
add the Superiority Die to the attack's damage roll. [...] You can use only one maneuver
per attack."

The Battle Master is level 5 at 0, with Speed 30: a longsword at +6 against AC 15 for
1d8 + 3, so an 8 misses and a 9 hits, and four d8s. It may attack twice.
"""

from collections.abc import Callable

import pytest
from battle_master_fixtures import battle_master, dice, fight, one, take
from mastery_fixtures import HERO, LATER, at

from dndsim.actions.attack import Attack
from dndsim.actions.dodge import Dodge
from dndsim.actions.move import Move
from dndsim.actions.unarmed import ShoveDown
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.commanders_strike import (
    CommandersStrike,
)
from dndsim.features.classes.fighter.battle_master.lunging_attack import LungingAttack
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.rules.enums import ActionCost, Condition
from golden_harness import Strike
from weapon_fixtures import HANDAXE, LONGSWORD


def lunging(
    *features: type[Feature],
    away: int = 2,
    weapon: Weapon = LONGSWORD,
    allies: tuple[Creature, ...] = (),
    rolls: tuple[int, ...] = (),
) -> tuple[World, Creature, Creature]:
    """The Bonus Action taken, and the foe `away` squares off."""
    world, hero, foe = fight(
        *features,
        LungingAttack,
        rolls=rolls,
        hero=battle_master(weapon=weapon),
        foes=[one("Foe", cell=away)],
        allies=allies,
    )
    hero.economy.allow_attacks(2)
    assert take(world, hero, LungingAttack)
    return world, hero, foe


def walks(world: World, hero: Creature, foe: Creature) -> None:
    Move(hero, foe, world=world).execute(rng=ScriptedRng([]))


def hits(world: World, hero: Creature, foe: Creature, *faces: int) -> int:
    rng = ScriptedRng(faces)
    dealt = Attack(hero, foe, world=world).execute(rng=rng).damage_dealt
    assert rng.exhausted
    return dealt


def test_it_is_the_dash_action_for_a_die() -> None:
    _, hero, _ = lunging()
    # 30 and 30 more.
    assert hero.economy.movement_ft == 60
    assert dice(hero) == 3
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert hero.economy.can_spend(ActionCost.ACTION)


@pytest.mark.parametrize("away", [2, 5])
def test_a_hit_after_5_feet_or_more_has_the_die_once(away: int) -> None:
    world, hero, foe = lunging(away=away)
    walks(world, hero, foe)
    # 5 + 3 + 4 = 12, then 5 + 3 = 8.
    assert hits(world, hero, foe, 9, 5, 4) == 12
    assert hits(world, hero, foe, 9, 5) == 8
    # The one expended with the Bonus Action.
    assert dice(hero) == 3


def test_a_critical_hit_doubles_the_die() -> None:
    world, hero, foe = lunging()
    walks(world, hero, foe)
    # 1 + 2 + 3 = 6, and 4 + 6 = 10.
    assert hits(world, hero, foe, 20, 1, 2, 4, 6) == 16


def test_not_without_a_move() -> None:
    world, hero, foe = lunging(away=1)
    # 5 + 3 = 8.
    assert hits(world, hero, foe, 9, 5) == 8


def test_a_move_before_the_dash_does_not_count() -> None:
    # 5 + 3 = 8, with no die.
    world, hero, foe = fight(LungingAttack, foes=[one("Foe", cell=2)])
    walks(world, hero, foe)
    assert take(world, hero, LungingAttack)
    assert hits(world, hero, foe, 9, 5) == 8


def test_an_attack_between_spoils_it() -> None:
    world, hero, foe = lunging()
    walks(world, hero, foe)
    # 8 + 6 = 14 misses; the next, 5 + 3 = 8.
    assert hits(world, hero, foe, 8) == 0
    assert hits(world, hero, foe, 9, 5) == 8


def test_and_another_move_gives_it_back() -> None:
    world, hero, foe = lunging()
    walks(world, hero, foe)
    assert hits(world, hero, foe, 8) == 0
    other = one("Other", cell=4)
    world.seat(other, "foes")
    walks(world, hero, other)
    # 5 + 3 + 4 = 12.
    assert hits(world, hero, other, 9, 5, 4) == 12


def _shove(world: World, hero: Creature, foe: Creature) -> None:
    ShoveDown(hero, foe, world=world).execute(rng=ScriptedRng([20]))


def _dodge(world: World, hero: Creature, foe: Creature) -> None:
    hero.economy.grant(ActionCost.ACTION)
    Dodge(hero).execute(rng=ScriptedRng([]))


def _command(world: World, hero: Creature, foe: Creature) -> None:
    # The ally's Unarmed Strike: 11 + 3 = 14 misses.
    assert take(world, hero, CommandersStrike)


@pytest.mark.parametrize("between", [_shove, _dodge, _command])
def test_so_does_anything_else_done_between(
    between: Callable[[World, Creature, Creature], None],
) -> None:
    ally = one("Ally", cell=3, seat=LATER)
    world, hero, foe = lunging(CommandersStrike, allies=(ally,), rolls=(11,))
    walks(world, hero, foe)
    between(world, hero, foe)
    # 5 + 3 = 8.
    assert hits(world, hero, foe, 9, 5) == 8


def test_only_a_melee_attack_of_the_attack_action(strike: Strike) -> None:
    world, hero, foe = lunging()
    walks(world, hero, foe)
    # No attack of the action: 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8

    world, hero, foe = lunging(away=6, weapon=HANDAXE)
    Move(hero, foe, world=world).execute(rng=ScriptedRng([]))
    far = one("Far", cell=8)
    world.seat(far, "foes")
    # Thrown over 15 feet, with the foe beside it, at Disadvantage: 5 + 3 = 8.
    assert hits(world, hero, far, 9, 10, 5) == 8


def test_it_is_the_attack_s_one_maneuver_ahead_of_any_other() -> None:
    world, hero, foe = lunging(TripAttack, rolls=(20,))
    walks(world, hero, foe)
    # 5 + 3 + 4 = 12, no second die and no save.
    assert hits(world, hero, foe, 9, 5, 4) == 12
    assert dice(hero) == 3
    assert not foe.has_condition(Condition.PRONE)
    # The second attack may have Trip Attack's.
    assert hits(world, hero, foe, 9, 5, 4) == 12
    assert dice(hero) == 2


def test_only_on_this_turn() -> None:
    # 5 + 3 = 8, with no die.
    world, hero, foe = lunging()
    walks(world, hero, foe)
    at(world, 1, HERO, TurnPhase.END)
    assert hits(world, hero, foe, 9, 5) == 8


def test_not_without_a_die() -> None:
    world, hero, _ = fight(LungingAttack)
    for _ in range(4):
        assert take(world, hero, LungingAttack)
        hero.economy.turn_started(30)
    assert not take(world, hero, LungingAttack)
