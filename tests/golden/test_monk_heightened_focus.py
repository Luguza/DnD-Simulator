"""Heightened Focus (XPHB 103): "You can expend 1 Focus Point to use Flurry of Blows and
make three Unarmed Strikes with it instead of two. When you expend a Focus Point to use
Patient Defense, you gain a number of Temporary Hit Points equal to two rolls of your
Martial Arts die. When you expend a Focus Point to use Step of the Wind, you can choose
a willing creature within 5 feet of yourself that is Large or smaller. You move the
creature with you until the end of your turn. The creature's movement doesn't provoke
Opportunity Attacks."

The Monk of `monk_fixtures.py` at level 10: proficiency +4, so an Unarmed Strike by
Strength hits AC 15 with an 11, for 1; ten Focus Points, a d8, and a DC of 8 + 0 + 4 =
12 for a Shove.
"""

from typing import Any

import pytest
from gate_fixtures import Watch

from dndsim.actions.move import Move
from dndsim.conditions.unconscious import Unconscious
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.heightened_focus import HeightenedFocus
from dndsim.features.classes.monk.patient_defense import (
    FocusedDefense,
    PatientDefense,
    PatientDisengage,
)
from dndsim.features.classes.monk.step_of_the_wind import (
    FocusedStep,
    StepDash,
    StepOfTheWind,
)
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Condition, Size
from monk_fixtures import ALLIES, HERO, MONK_TABLES, fight, monk, one, points, take

ALL = (FlurryOfBlows, PatientDefense, StepOfTheWind, HeightenedFocus)


def heightened(**more: Any) -> tuple[World, Creature, Creature]:
    return fight(*ALL, hero=monk(level=10), **more)


def test_three_strikes_for_one_point() -> None:
    world, hero, foe = heightened()
    assert take(world, hero, FlurryOfBlows.ID, [11, 11, 11])
    # 60 - 1 - 1 - 1, and 10 - 1.
    assert (foe.hp, points(hero)) == (57, 9)


def test_the_third_is_of_an_option_of_its_own() -> None:
    world, hero, foe = heightened()
    # 11 fails against 12.
    take(world, hero, FlurryOfBlows.ID, [11, 11, 11], third_option="shove_prone")
    # 60 - 1 - 1.
    assert foe.hp == 58
    assert foe.has_condition(Condition.PRONE)


def test_the_third_finds_nobody() -> None:
    world, hero, foe = heightened(foes=[one("Foe", hp=2)])
    take(world, hero, FlurryOfBlows.ID, [11, 11])
    # 2 - 1 - 1, and no third d20 is rolled.
    assert foe.hp == 0


def test_patient_defense_gives_temporary_hit_points_for_a_point() -> None:
    world, hero, _ = heightened(rolls=[5, 7])
    take(world, hero, FocusedDefense.ID)
    # 5 + 7.
    assert hero.temp_hp == 12


def test_the_free_ones_gain_nothing() -> None:
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    world, hero, _ = heightened(allies=[ally], foes=[one("Foe", cell=Cell(10, 0))])
    take(world, hero, PatientDisengage.ID)
    assert hero.temp_hp == 0
    hero.economy.turn_started(hero.speed_ft)
    take(world, hero, StepDash.ID)
    walk(world, hero)
    assert ally.position == Cell(-1, 0)


def walk(world: World, hero: Creature) -> None:
    """Toward the first foe, until it is in reach."""
    foe = next(one for one in world if one.name == "Foe")
    Move(hero, foe, world=world).execute(rng=ScriptedRng([]))


@pytest.mark.parametrize("unconscious", [False, True])
def test_step_of_the_wind_takes_a_companion_along(unconscious: bool) -> None:
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    if unconscious:
        ally.effects.apply(Unconscious(ally))
    foe, guard = one("Foe", cell=Cell(10, 0)), one("Guard", cell=Cell(-2, 0))
    world, hero, _ = heightened(allies=[ally], foes=[foe, guard])
    watch = Watch(guard)
    guard.attach(watch)
    take(world, hero, FocusedStep.ID, companion="allies")
    walk(world, hero)
    # It went 50 feet less the foe's 5, and the ally is beside it, one square behind.
    assert (hero.position.x, hero.distance_to(ally)) == (9, 5)
    assert ally.position.x == 8
    # It left the guard's reach and provoked nothing.
    assert watch.offers == 0


def test_only_until_the_end_of_the_turn() -> None:
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    world, hero, _ = heightened(allies=[ally], foes=[one("Foe", cell=Cell(10, 0))])
    take(world, hero, FocusedStep.ID, companion="allies")
    world.clock.expire_after(TimeKey(1, HERO, TurnPhase.END))
    walk(world, hero)
    assert ally.position == Cell(-1, 0)


@pytest.mark.parametrize("case", ["nobody", "far", "huge", "foe"])
def test_whom_it_does_not_take(case: str) -> None:
    size = Size.HUGE if case == "huge" else Size.MEDIUM
    cell = {"far": Cell(-2, 0), "huge": Cell(-3, 0)}.get(case, Cell(-1, 0))
    other = one("Other", cell=cell, seat=ALLIES, size=size)
    sides: dict[str, Any] = {"foes": [one("Foe", cell=Cell(10, 0))]}
    sides["foes" if case == "foe" else "allies"] = [*sides["foes"], other]
    if case != "foe":
        sides["allies"] = [other]
    world, hero, _ = heightened(**sides)
    chosen = {
        "nobody": "allies.within(0)",
        "foe": "nearest of enemies",
    }.get(case, "allies")
    take(world, hero, FocusedStep.ID, companion=chosen)
    walk(world, hero)
    assert hero.position != Cell(0, 0)
    assert other.position == cell


def test_without_it_the_three_are_as_they_were() -> None:
    world, hero, foe = fight(*ALL[:3], hero=monk(level=10))
    take(world, hero, FlurryOfBlows.ID, [11, 11])
    # 60 - 1 - 1.
    assert foe.hp == 58
    hero.economy.turn_started(hero.speed_ft)
    take(world, hero, FocusedDefense.ID)
    assert hero.temp_hp == 0


def test_the_profile() -> None:
    feature = HeightenedFocus(monk(level=10), tables=MONK_TABLES)
    # Three strikes for two.
    assert HeightenedFocus.BUFF_PROFILE.of(feature) == Perturbation(extra_attacks=1)
