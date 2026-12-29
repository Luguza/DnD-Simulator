"""Cunning Action (XPHB 129): "On your turn, you can take one of the following
actions as a Bonus Action: Dash, Disengage, or Hide."

The Rogue has a Speed of 30 feet and stands 5 feet west of an enemy that counts
who leaves its reach. Hide has no Command yet (`CunningAction.NEEDS_HOOK`).
"""

from typing import Any

from dndsim.actions.base import Action
from dndsim.actions.move import Retreat
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.rogue.cunning_action import (
    CunningAction,
    CunningDash,
    CunningDisengage,
)
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost
from interaction_fixtures import creature


class Watch(HookSource):
    """Counts the offers of an Opportunity Attack its owner gets."""

    ID = "test.watch"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.offers = 0

    @hook("on_leave_reach")
    def offered(self, ctx: LeaveReachContext) -> R:
        self.offers += 1
        return R.SKIPPED


def on_its_turn() -> tuple[World, Creature, Creature, Watch, dict[str, Action[Any]]]:
    """The world, the Rogue, its enemy and what that sees, and the Commands."""
    rogue, enemy = creature("Rogue", level=2), creature("Enemy", cell=1)
    world = World()
    world.seat(rogue, "rogues")
    world.seat(enemy, "enemies")
    watch = Watch(enemy)
    enemy.attach(watch)
    feature = CunningAction(rogue)
    rogue.attach(feature)
    rogue.economy.turn_started(rogue.speed_ft)
    return world, rogue, enemy, watch, {c.ID: c for c in feature.commands(world)}


def test_the_dash_costs_the_bonus_action_and_not_the_action() -> None:
    _, rogue, _, _, commands = on_its_turn()
    commands[CunningDash.ID].execute(rng=ScriptedRng([]))
    # Speed 30, and as much again.
    assert rogue.economy.movement_ft == 60
    assert rogue.economy.can_spend(ActionCost.ACTION)
    assert not rogue.economy.can_spend(ActionCost.BONUS_ACTION)
    # One Bonus Action takes one of them.
    assert not any(command.is_legal() for command in commands.values())


def test_the_disengage_costs_the_bonus_action_and_provokes_nothing() -> None:
    world, rogue, enemy, watch, commands = on_its_turn()
    commands[CunningDisengage.ID].execute(rng=ScriptedRng([]))
    assert rogue.economy.can_spend(ActionCost.ACTION)
    assert not rogue.economy.can_spend(ActionCost.BONUS_ACTION)
    Retreat(rogue, enemy, world=world).execute(rng=ScriptedRng([]))
    # 30 feet west of where it stood, 5 feet away.
    assert rogue.distance_to(enemy) == 35
    assert watch.offers == 0


def test_the_same_retreat_without_it_provokes() -> None:
    world, rogue, enemy, watch, _ = on_its_turn()
    Retreat(rogue, enemy, world=world).execute(rng=ScriptedRng([]))
    assert watch.offers == 1


def test_a_second_bonus_action_takes_either_again() -> None:
    # Neither the quote nor Disengage bars a second one, wasted as it is.
    _, rogue, _, _, commands = on_its_turn()
    commands[CunningDisengage.ID].execute(rng=ScriptedRng([]))
    rogue.economy.grant(ActionCost.BONUS_ACTION)
    assert commands[CunningDisengage.ID].is_legal()
    assert commands[CunningDash.ID].is_legal()
