"""Tactical Shift (XPHB 92): "Whenever you activate your Second Wind with a Bonus
Action, you can move up to half your Speed without provoking Opportunity Attacks."

The Fighter is level 5 with a Speed of 30 feet, half of which is 15, and 10 hit points
left. One enemy is 25 feet away and another beside it.
"""

import pytest
from gate_fixtures import Watch, arm, hero_of, takes
from mastery_fixtures import FOES, seated

from dndsim.apl.apl import Apl, Entry
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.second_wind import SecondWind
from dndsim.features.classes.fighter.tactical_shift import TacticalShift
from dndsim.features.classes.rogue.aiming import Planted
from interaction_fixtures import creature

CLOSER = "toward farthest of enemies until in_reach"
"""To the enemy 25 feet away."""


def field(where: str | None) -> tuple[World, Creature, Creature, Watch, Apl]:
    """The Fighter's turn; its policy takes Second Wind and walks `where`."""
    hero = hero_of(5)
    hero.hp = 10
    enemy, beside = creature("Enemy", cell=5), creature("Beside", cell=-1)
    enemy.initiative = beside.initiative = FOES
    world = seated([hero], [enemy, beside], ScriptedRng([]))
    watch = Watch(beside)
    beside.attach(watch)
    with_ = () if where is None else (("shift", where),)
    entries = [Entry(SecondWind.ID, with_=with_)]
    policy = arm(hero, world, entries, SecondWind, TacticalShift)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, enemy, watch, policy


def test_half_the_speed_and_nobody_provoked() -> None:
    world, hero, enemy, watch, policy = field(CLOSER)
    assert takes(world, hero, policy, 7) == SecondWind.ID
    # 10 + 7 + 5 = 22 hit points; 25 - 15 = 10 feet away; and the turn's own 30
    # feet are left.
    assert hero.hp == 22
    assert hero.distance_to(enemy) == 10
    assert hero.economy.movement_ft == 30
    assert watch.offers == 0


@pytest.mark.parametrize("where", ["hold", None])
def test_it_can_stay(where: str | None) -> None:
    world, hero, enemy, _, policy = field(where)
    takes(world, hero, policy, 7)
    # Written or by default: healed, and 25 feet away still.
    assert hero.hp == 22
    assert hero.distance_to(enemy) == 25


def test_at_speed_0_it_walks_nowhere() -> None:
    world, hero, enemy, _, policy = field(CLOSER)
    hero.effects.apply(Planted(hero, duration=Duration.until_end_of_current_turn()))
    # Half of 0 feet.
    takes(world, hero, policy, 7)
    assert hero.distance_to(enemy) == 25
