"""Step of the Wind (XPHB 101): "You can take the Dash action as a Bonus Action.
Alternatively, you can expend 1 Focus Point to take both the Disengage and Dash actions
as a Bonus Action, and your jump distance is doubled for the turn."

The Monk of `monk_fixtures.py` has a Speed of 30 feet, five Focus Points, and a foe 5
feet to its east. Nobody jumps (`StepOfTheWind.NEEDS_HOOK`).
"""

from gate_fixtures import Watch

from dndsim.actions.disengage import disengaged
from dndsim.actions.move import Retreat
from dndsim.conditions.grappled import Grappled
from dndsim.core.rng import ScriptedRng
from dndsim.features.classes.monk.step_of_the_wind import (
    FocusedStep,
    StepDash,
    StepOfTheWind,
)
from dndsim.rules.enums import ActionCost
from monk_fixtures import fight, points, take


def test_the_free_one_is_a_dash_for_the_bonus_action() -> None:
    world, hero, foe = fight(StepOfTheWind)
    watch = Watch(foe)
    foe.attach(watch)
    assert take(world, hero, StepDash.ID)
    # 30 + 30, and none of the five points.
    assert (hero.economy.movement_ft, points(hero)) == (60, 5)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    Retreat(hero, foe, world=world).execute(rng=ScriptedRng([]))
    # It walked out of one reach.
    assert watch.offers == 1


def test_for_a_point_it_disengages_too() -> None:
    world, hero, foe = fight(StepOfTheWind)
    watch = Watch(foe)
    foe.attach(watch)
    assert take(world, hero, FocusedStep.ID)
    # 30 + 30, and 5 - 1.
    assert (hero.economy.movement_ft, points(hero)) == (60, 4)
    assert disengaged(hero)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    Retreat(hero, foe, world=world).execute(rng=ScriptedRng([]))
    # Nobody may answer.
    assert watch.offers == 0


def test_neither_at_speed_0() -> None:
    world, hero, foe = fight(StepOfTheWind)
    hero.effects.apply(Grappled(hero, caster=foe))
    assert not take(world, hero, StepDash.ID)
    assert not take(world, hero, FocusedStep.ID)


def test_without_a_point_only_the_free_one() -> None:
    world, hero, _ = fight(StepOfTheWind)
    hero.resources.spend("monk.monks_focus", 5)
    assert not take(world, hero, FocusedStep.ID)
    assert take(world, hero, StepDash.ID)
