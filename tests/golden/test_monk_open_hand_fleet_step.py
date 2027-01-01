"""Fleet Step (XPHB 107): "When you take a Bonus Action other than Step of the Wind, you
can also use Step of the Wind immediately after that Bonus Action." Step of the Wind
(XPHB 101): "You can take the Dash action as a Bonus Action. Alternatively, you can
expend 1 Focus Point to take both the Disengage and Dash actions as a Bonus Action."

The Monk of `monk_fixtures.py` at level 11, with a Speed of 30 feet and eleven Focus
Points; a 1 misses. Nobody jumps (`FleetStep.NEEDS_HOOK`).
"""

from typing import Any

import pytest

from dndsim.actions.attack import Attack
from dndsim.actions.disengage import disengaged
from dndsim.actions.dodge import Dodge
from dndsim.actions.move import Retreat
from dndsim.actions.unarmed import ShoveDown
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.observers import action_taken
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.classes.monk.bonus_unarmed_strike import BonusUnarmedStrike
from dndsim.features.classes.monk.extra_attack import ExtraAttack
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.heightened_focus import HeightenedFocus
from dndsim.features.classes.monk.open_hand.fleet_step import (
    FleetDash,
    FleetFocus,
    FleetStep,
)
from dndsim.features.classes.monk.patient_defense import PatientDefense
from dndsim.features.classes.monk.step_of_the_wind import (
    FocusedStep,
    StepDash,
    StepOfTheWind,
)
from dndsim.rules.enums import ActionCost
from golden_harness import Strike
from monk_fixtures import ALLIES, fight, monk, one, points, take

ALL = (
    BonusUnarmedStrike,
    FlurryOfBlows,
    PatientDefense,
    StepOfTheWind,
    HeightenedFocus,
    ExtraAttack,
    FleetStep,
)


def striking(**more: Any) -> tuple[World, Creature, Creature]:
    """After a Bonus Action."""
    world, hero, foe = fight(*ALL, hero=monk(level=11), **more)
    assert take(world, hero, BonusUnarmedStrike.ID, [1])
    return world, hero, foe


def attack(hero: Creature, foe: Creature) -> None:
    Attack(hero, foe, weapon=UNARMED_STRIKE).execute(rng=ScriptedRng([1]))


def test_the_dash_after_a_bonus_action() -> None:
    world, hero, _ = striking()
    assert take(world, hero, FleetDash.ID)
    # 30 + 30, and no point.
    assert (hero.economy.movement_ft, points(hero)) == (60, 11)
    assert not disengaged(hero)
    # Once.
    assert not take(world, hero, FleetDash.ID)
    assert not take(world, hero, FleetFocus.ID)


def test_and_the_disengage_for_a_point() -> None:
    world, hero, _ = striking()
    assert take(world, hero, FleetFocus.ID)
    # 30 + 30, and 11 - 1.
    assert (hero.economy.movement_ft, points(hero)) == (60, 10)
    assert disengaged(hero)
    assert not take(world, hero, FleetFocus.ID)


def test_it_takes_a_companion_along() -> None:
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    world, hero, foe = striking(allies=[ally])
    take(world, hero, FleetFocus.ID, companion="allies")
    Retreat(hero, foe, world=world).execute(rng=ScriptedRng([]))
    # West with 30 + 30 feet, and the ally is put down in the next space.
    assert hero.position != Cell(0, 0)
    assert hero.distance_to(ally) == 5


@pytest.mark.parametrize("step", [StepDash.ID, FocusedStep.ID])
def test_not_after_step_of_the_wind(step: str) -> None:
    world, hero, _ = fight(*ALL, hero=monk(level=11))
    take(world, hero, step)
    assert not take(world, hero, FleetDash.ID)
    assert not take(world, hero, FleetFocus.ID)


def test_not_for_an_action_or_nothing() -> None:
    world, hero, _ = fight(*ALL, hero=monk(level=11))
    assert not take(world, hero, FleetDash.ID)
    Dodge(hero).execute(rng=ScriptedRng([]))
    assert not take(world, hero, FleetDash.ID)


@pytest.mark.parametrize("case", ["action", "attack", "free attack", "walk", "turn"])
def test_only_immediately_after(case: str, strike: Strike) -> None:
    world, hero, foe = striking()
    if case == "action":
        Dodge(hero).execute(rng=ScriptedRng([]))
    elif case == "attack":
        attack(hero, foe)
    elif case == "free attack":
        # One that costs nothing, as the extra attack of a weapon with Nick.
        strike(hero, foe, [1], weapon=UNARMED_STRIKE)
    elif case == "walk":
        Retreat(hero, foe, world=world).execute(rng=ScriptedRng([]))
    else:

        class Idle:
            def choose(self, actor: Creature, offers: object) -> None:
                return None

        take_turn(world, hero, 2, policy=Idle(), rng=ScriptedRng([]))
        hero.economy.turn_started(hero.speed_ft)
    assert not take(world, hero, FleetDash.ID)


@pytest.mark.parametrize("shove", [False, True])
def test_between_two_attacks(shove: bool) -> None:
    world, hero, foe = fight(*ALL, hero=monk(level=11))
    attack(hero, foe)
    take(world, hero, BonusUnarmedStrike.ID, [1])
    assert hero.economy.attacks == 1
    if shove:
        ShoveDown(hero, foe, world=world).execute(rng=ScriptedRng([20]))
    else:
        attack(hero, foe)
    assert not take(world, hero, FleetDash.ID)


def test_a_bonus_action_a_handler_takes_opens_it_too() -> None:
    world, hero, _ = fight(*ALL, hero=monk(level=11))
    action_taken(hero, "test.bonus", None, ActionCost.BONUS_ACTION)
    assert take(world, hero, FleetDash.ID)


def test_not_without_a_point_for_the_second() -> None:
    world, hero, _ = striking()
    hero.resources.spend("monk.monks_focus", 11)
    assert not take(world, hero, FleetFocus.ID)
    assert take(world, hero, FleetDash.ID)
