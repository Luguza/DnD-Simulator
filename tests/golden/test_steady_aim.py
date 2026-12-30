"""Steady Aim (XPHB 129): a Bonus Action for Advantage on the next attack roll of
the turn, only before moving, and at the price of a Speed of 0 until the turn ends.

The Rogue is level 5 with Dexterity 16: +3, proficiency +3, so a rapier is +6 for
1d8 + 3 against AC 15. Two faces in a script are a roll with Advantage.
"""

from typing import Final

from dndsim.actions.move import Retreat
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.rogue.steady_aim import SteadyAim, TakeAim
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, Outcome
from golden_harness import Strike
from interaction_fixtures import creature
from weapon_fixtures import RAPIER

SEAT: Final = InitiativeKey(15, 16, player_character=True, tiebreak=0.5)
FOES: Final = InitiativeKey(10, 10, player_character=False, tiebreak=0.5)


def on_its_turn() -> tuple[World, Creature, Creature, TakeAim]:
    """Round 1, at the start of the Rogue's turn, its enemy 5 feet east."""
    rogue = creature("Rogue", dexterity=16, weapon=RAPIER)
    enemy = creature("Enemy", cell=1)
    rogue.initiative, enemy.initiative = SEAT, FOES
    world = World()
    world.seat(rogue, "rogues")
    world.seat(enemy, "enemies")
    steady = SteadyAim(rogue)
    rogue.attach(steady)
    begin_turn(world, rogue, 1)
    return world, rogue, enemy, TakeAim(rogue, steady)


def begin_turn(world: World, rogue: Creature, round_number: int) -> None:
    world.clock.expire_before(TimeKey(round_number, SEAT, TurnPhase.START))
    rogue.economy.turn_started(rogue.pace_ft)


def test_the_next_attack_roll_has_advantage_and_the_one_after_has_not(
    strike: Strike,
) -> None:
    _, rogue, enemy, aim = on_its_turn()
    aim.execute(rng=ScriptedRng([]))
    assert not rogue.economy.can_spend(ActionCost.BONUS_ACTION)
    # max(2, 12) + 6 = 18 hits; 5 + 3 = 8.
    assert strike(rogue, enemy, [2, 12, 5]).damage_dealt == 8
    # One d20: 2 + 6 = 8 misses.
    assert strike(rogue, enemy, [2]).outcome is Outcome.MISS


def test_a_miss_uses_the_advantage_up(strike: Strike) -> None:
    _, rogue, enemy, aim = on_its_turn()
    aim.execute(rng=ScriptedRng([]))
    # max(2, 8) + 6 = 14 misses, then one d20: 8 + 6 = 14 misses.
    assert strike(rogue, enemy, [2, 8]).outcome is Outcome.MISS
    assert strike(rogue, enemy, [8]).outcome is Outcome.MISS


def test_the_speed_is_0_until_the_turn_ends_whatever_the_attack_used_up(
    strike: Strike,
) -> None:
    world, rogue, enemy, aim = on_its_turn()
    aim.execute(rng=ScriptedRng([]))
    assert rogue.speed_ft == 0
    strike(rogue, enemy, [2, 12, 5])
    assert rogue.speed_ft == 0
    assert rogue.economy.movement_ft == 0
    world.clock.expire_after(TimeKey(1, SEAT, TurnPhase.END))
    # The Speed it had.
    assert rogue.speed_ft == 30


def test_an_unused_aim_is_gone_when_the_turn_ends(strike: Strike) -> None:
    world, rogue, enemy, aim = on_its_turn()
    aim.execute(rng=ScriptedRng([]))
    world.clock.expire_after(TimeKey(1, SEAT, TurnPhase.END))
    # One d20: 9 + 6 = 15 hits; 5 + 3 = 8.
    assert strike(rogue, enemy, [9, 5]).damage_dealt == 8


def test_it_cannot_be_used_after_moving_until_the_next_turn() -> None:
    world, rogue, enemy, aim = on_its_turn()
    assert aim.is_legal()
    Retreat(rogue, enemy, world=world).execute(rng=ScriptedRng([]))
    assert not aim.is_legal()
    begin_turn(world, rogue, 2)
    assert aim.is_legal()


def test_movement_gained_and_not_walked_is_no_move() -> None:
    _, rogue, _, aim = on_its_turn()
    rogue.economy.grant_movement(30)
    assert aim.is_legal()


def test_the_profile() -> None:
    steady = SteadyAim(creature("Rogue"))
    assert SteadyAim.BUFF_PROFILE is not None
    assert SteadyAim.BUFF_PROFILE.of(steady) == Perturbation(
        advantage=True, speed=0, duration=Duration.until_end_of_current_turn()
    )
