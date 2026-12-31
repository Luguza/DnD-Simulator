"""Infiltration Expertise (XPHB 134): "Roving Aim. Your Speed isn't reduced to 0 by
using Steady Aim." Steady Aim (XPHB 129): "As a Bonus Action, you give yourself
Advantage on your next attack roll on the current turn. You can use this feature only
if you haven't moved during this turn, and after you use it, your Speed is 0 until the
end of the current turn."

The Rogue is level 9 with Dexterity 16: +3, proficiency +4, a rapier at +7 for 1d8 + 3,
and Speed 30. The foe, 5 feet from it, has AC 15.
"""

import pytest
from mastery_fixtures import FOES, HERO, at

from dndsim.actions.move import Retreat
from dndsim.conditions.restrained import Restrained
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.rogue.assassin.infiltration_expertise import (
    InfiltrationExpertise,
)
from dndsim.features.classes.rogue.steady_aim import SteadyAim, TakeAim
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost
from golden_harness import Strike
from interaction_fixtures import creature
from weapon_fixtures import RAPIER


def fight(*, roving: bool = True) -> tuple[World, Creature, Creature, SteadyAim]:
    rogue = creature("Rogue", dexterity=16, level=9, weapon=RAPIER)
    foe = creature("Foe", cell=1)
    rogue.initiative, foe.initiative = HERO, FOES
    world = World()
    world.seat(rogue, "rogues")
    world.seat(foe, "foes")
    steady = SteadyAim(rogue)
    rogue.attach(steady)
    if roving:
        rogue.attach(InfiltrationExpertise(rogue))
    at(world, 1, HERO)
    rogue.economy.turn_started(rogue.speed_ft)
    return world, rogue, foe, steady


@pytest.mark.parametrize(
    ("roving", "left"),
    # "isn't reduced to 0", and "your Speed is 0".
    [(True, 30), (False, 0)],
)
def test_the_speed_after_steady_aim(roving: bool, left: int) -> None:
    _, rogue, _, steady = fight(roving=roving)
    TakeAim(rogue, steady).execute(rng=ScriptedRng([]))
    assert (rogue.speed_ft, rogue.economy.movement_ft) == (left, left)
    assert not rogue.economy.can_spend(ActionCost.BONUS_ACTION)


def test_the_next_attack_has_its_advantage(strike: Strike) -> None:
    _, rogue, foe, steady = fight()
    TakeAim(rogue, steady).execute(rng=ScriptedRng([]))
    # max(2, 8) + 7 = 15 hits; 5 + 3 = 8.
    assert strike(rogue, foe, [2, 8, 5]).damage_dealt == 8


def test_still_only_before_moving() -> None:
    world, rogue, foe, steady = fight()
    aim = TakeAim(rogue, steady)
    assert aim.is_legal()
    Retreat(rogue, foe, world=world).execute(rng=ScriptedRng([]))
    assert not aim.is_legal()


def test_what_else_takes_the_speed_still_does() -> None:
    _, rogue, foe, steady = fight()
    rogue.effects.apply(Restrained(rogue, caster=foe))
    TakeAim(rogue, steady).execute(rng=ScriptedRng([]))
    assert rogue.speed_ft == 0


@pytest.mark.parametrize(
    ("roving", "left"),
    # The Speed of 30 it keeps, and "your Speed is 0".
    [(True, 30), (False, 0)],
)
def test_the_profile_of_steady_aim(roving: bool, left: int) -> None:
    _, _, _, steady = fight(roving=roving)
    assert SteadyAim.BUFF_PROFILE is not None
    assert SteadyAim.BUFF_PROFILE.of(steady) == Perturbation(
        advantage=True, speed=left, duration=Duration.until_end_of_current_turn()
    )
