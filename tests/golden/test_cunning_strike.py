"""Cunning Strike (XPHB 129) and its effects: Poison, Trip and Withdraw, each for
1d6 of the Sneak Attack, removed "before rolling", and each happening "immediately
after the attack's damage is dealt".

The Rogue is level 5 with Dexterity 16: +3, proficiency +3, DC 8 + 3 + 3 = 14, and
Sneak Attack 3d6, 2d6 with an effect. Its rapier is +6 for 1d8 + 3, with Advantage.
The enemy has AC 15, 60 hit points and +0 on every save. What the attack rolls is
in `strike`'s script, and the save after it in the world's.
"""

from collections.abc import Sequence
from types import MappingProxyType
from typing import Any, Final

import pytest

from dndsim.actions.base import Action
from dndsim.actions.move import Move, Retreat
from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.aiming import Planted
from dndsim.features.classes.rogue.cunning_strike import CunningStrike
from dndsim.features.classes.rogue.poison import Poison
from dndsim.features.classes.rogue.trip import Trip
from dndsim.features.classes.rogue.withdraw import Withdraw
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, Condition, Outcome, SaveRepeat, Size
from golden_harness import Strike
from interaction_fixtures import SNEAK, WEAPON, Unseen, creature, sneak
from weapon_fixtures import RAPIER

SEAT: Final = InitiativeKey(15, 16, player_character=True, tiebreak=0.5)
FOES: Final = InitiativeKey(10, 10, player_character=False, tiebreak=0.5)
EFFECTS: Final[tuple[type[Feature], ...]] = (Poison, Trip, Withdraw)
AWAY: Final = "away_from nearest of enemies to 60 ft"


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


class Waits:
    """A policy that ends its turn."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


def enemy_of(size: Size = Size.MEDIUM, hp: int = 60) -> Creature:
    return Creature(
        name="Enemy",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)),
            max_hp=hp,
            size=size,
        ),
        position=Cell(1, 0),
        armour=Armour.natural(15),
        initiative=FOES,
    )


def fight(
    *chosen: str,
    saves: Sequence[int] = (),
    enemy: Creature | None = None,
    advantage: bool = True,
    base: tuple[type[Feature], ...] = (CunningStrike,),
) -> tuple[World, Creature, Creature]:
    """Round 1, on the Rogue's turn: its policy adds the effects `chosen`, and
    the world's dice are `saves`."""
    rogue = creature("Rogue", dexterity=16, weapon=RAPIER)
    rogue.initiative = SEAT
    enemy = enemy_of() if enemy is None else enemy
    world = World(rng=ScriptedRng(saves))
    world.seat(rogue, "rogues")
    world.seat(enemy, "enemies")
    world.clock.expire_before(TimeKey(1, SEAT, TurnPhase.START))
    rogue.economy.turn_started(rogue.speed_ft)
    # Not first, which is the order a build may name them in.
    for feature in (*EFFECTS, *base):
        rogue.attach(feature(rogue))
    sneak(rogue)
    if advantage:
        rogue.attach(Unseen(rogue))
    chosen_with = tuple((name, AWAY if name == "withdraw" else "1") for name in chosen)
    row = Entry(CunningStrike.ID, with_=chosen_with)
    params = tuple(param for feature in EFFECTS for param in feature.PARAMS)
    apl = Apl([row], actions=[row.action], params={row.action: params})
    rogue.dispatcher.bind(gate=apl.bind(rogue, world))
    return world, rogue, enemy


# --- What it costs -------------------------------------------------------------


def test_an_effect_costs_one_sneak_attack_die(strike: Strike) -> None:
    world, rogue, enemy = fight("poison", saves=[14])
    # max(2, 12) + 6 = 18 hits; rapier 5 + 3 = 8; Sneak Attack 2d6: 4 + 5 = 9.
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 9}
    assert struck.damage_dealt == 17


def test_the_die_is_gone_before_a_critical_hit_doubles_the_rest(
    strike: Strike,
) -> None:
    world, rogue, enemy = fight("poison", saves=[14])
    # Rapier 2d8 of 1s + 3 = 5; (3 - 1) * 2 = 4d6 of 2s = 8.
    struck = strike(rogue, enemy, [20, 1, 1, 1, 2, 2, 2, 2], world=world)
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 5, SNEAK: 8}


def test_no_effect_chosen_costs_nothing(strike: Strike) -> None:
    world, rogue, enemy = fight()
    # The whole 3d6: 4 + 5 + 6 = 15.
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5, 6], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert not enemy.conditions


def test_a_hit_with_no_sneak_attack_has_no_effect(strike: Strike) -> None:
    world, rogue, enemy = fight("poison", advantage=False)
    # One d20, 12 + 6 = 18 hits; 5 + 3 = 8, and nobody saves.
    struck = strike(rogue, enemy, [12, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8}
    assert not enemy.conditions


def test_the_second_hit_of_a_turn_has_no_effect(strike: Strike) -> None:
    world, rogue, enemy = fight("trip", saves=[14])
    strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    # Sneak Attack is spent, so there is nothing to add an effect to.
    second = strike(rogue, enemy, [2, 12, 5], world=world)
    assert second.parts_by_source == {WEAPON: 8}


def test_one_sneak_attack_has_one_effect(strike: Strike) -> None:
    # A 1 on the one save there is. It is for Poison, whose feature `fight()`
    # attaches first, whatever order the policy names them in.
    world, rogue, enemy = fight("trip", "poison", saves=[1])
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 9}
    assert enemy.conditions == {Condition.POISONED}


def test_an_effect_without_cunning_strike_is_nothing(strike: Strike) -> None:
    # The Rapier's 5 + 3 = 8, and no die forgone: 4 + 5 + 6 = 15.
    world, rogue, enemy = fight("poison", base=())
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5, 6], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert not enemy.conditions


def test_a_target_the_damage_kills_does_not_save(strike: Strike) -> None:
    # 8 + 9 = 17 damage to 17 hit points, "after the attack's damage is dealt".
    world, rogue, enemy = fight("poison", enemy=enemy_of(hp=17))
    strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert enemy.dead
    assert not enemy.conditions


# --- Poison ----------------------------------------------------------------------


def poisoned(d20: int, strike: Strike) -> tuple[World, Creature]:
    world, rogue, enemy = fight("poison", saves=[d20])
    strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    return world, enemy


@pytest.mark.parametrize(("d20", "lands"), [(13, True), (14, False)])
def test_poison_is_a_constitution_save_against_14(
    strike: Strike, d20: int, lands: bool
) -> None:
    _, enemy = poisoned(d20, strike)
    assert enemy.has_condition(Condition.POISONED) is lands


@pytest.mark.parametrize(("d20", "stays"), [(13, True), (14, False)])
def test_the_poisoned_target_repeats_the_save_at_the_end_of_its_turn(
    strike: Strike, d20: int, stays: bool
) -> None:
    world, enemy = poisoned(1, strike)
    rng = ScriptedRng([d20])
    take_turn(world, enemy, 1, policy=Waits(), rng=rng)
    assert rng.exhausted
    assert enemy.has_condition(Condition.POISONED) is stays


def test_the_poison_lasts_one_minute(strike: Strike) -> None:
    world, enemy = poisoned(1, strike)
    # Ten rounds from the Rogue's turn in round 1.
    world.clock.expire_after(TimeKey(10, FOES, TurnPhase.END))
    assert enemy.has_condition(Condition.POISONED)
    world.clock.expire_before(TimeKey(11, SEAT, TurnPhase.START))
    assert not enemy.has_condition(Condition.POISONED)


def test_the_poisoned_targets_attacks_have_disadvantage(strike: Strike) -> None:
    world, enemy = poisoned(1, strike)
    rogue = next(one for one in world if one is not enemy)
    enemy.weapon = RAPIER
    # +0 and proficiency +2 against AC 15: min(20, 12) + 2 = 14 misses.
    assert strike(enemy, rogue, [20, 12]).outcome is Outcome.MISS


def test_the_poison_profile() -> None:
    profile = Poison.DEBUFF_PROFILE
    assert profile is not None
    rogue = creature("Rogue", dexterity=16)
    assert profile.of(Poison(rogue)) == Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.minutes(1),
        save=Save(Ability.CONSTITUTION, 14),  # 8 + 3 + 3
        repeat=SaveRepeat.TURN_END,
    )


# --- Trip ------------------------------------------------------------------------


@pytest.mark.parametrize(("d20", "lands"), [(13, True), (14, False)])
def test_trip_is_a_dexterity_save_against_14(
    strike: Strike, d20: int, lands: bool
) -> None:
    # 8 + 3 + 3 = 14 is the DC. The hit is 5 + 3 = 8, and 4 + 5 = 9 with a die
    # forgone.
    world, rogue, enemy = fight("trip", saves=[d20])
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 9}
    assert enemy.has_condition(Condition.PRONE) is lands


def test_a_large_target_can_be_tripped(strike: Strike) -> None:
    world, rogue, enemy = fight("trip", saves=[13], enemy=enemy_of(Size.LARGE))
    strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert enemy.has_condition(Condition.PRONE)


def test_a_huge_target_cannot_and_costs_no_die(strike: Strike) -> None:
    # 5 + 3 = 8, and all three dice: 4 + 5 + 6 = 15.
    world, rogue, enemy = fight("trip", enemy=enemy_of(Size.HUGE))
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5, 6], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert not enemy.has_condition(Condition.PRONE)


def test_the_trip_profile() -> None:
    profile = Trip.DEBUFF_PROFILE
    assert profile is not None
    rogue = creature("Rogue", dexterity=16)
    rogue.initiative = SEAT
    assert profile.of(Trip(rogue)) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(SEAT),
        save=Save(Ability.DEXTERITY, 14),  # 8 + 3 + 3
    )


# --- Withdraw --------------------------------------------------------------------


def test_withdraw_moves_half_the_speed_and_provokes_nothing(strike: Strike) -> None:
    world, rogue, enemy = fight("withdraw")
    watch = Watch(enemy)
    enemy.attach(watch)
    # All 30 feet of the turn's own movement are spent.
    rogue.economy.move(30)
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 9}
    # Half of 30 feet, from 5 feet away.
    assert rogue.distance_to(enemy) == 5 + 15
    assert watch.offers == 0


def test_withdraw_leaves_the_turns_movement_and_its_provoking_alone(
    strike: Strike,
) -> None:
    world, rogue, enemy = fight("withdraw")
    watch = Watch(enemy)
    enemy.attach(watch)
    strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert rogue.economy.movement_ft == 30
    # Back into its reach, 15 feet, and out of it again.
    Move(rogue, enemy, world=world).execute(rng=ScriptedRng([]))
    assert rogue.economy.movement_ft == 15
    Retreat(rogue, enemy, world=world).execute(rng=ScriptedRng([]))
    assert watch.offers == 1


def test_withdraw_works_on_another_creatures_turn(strike: Strike) -> None:
    # 5 + 3 = 8, and 4 + 5 = 9 with a die forgone; then half of 30 feet away.
    world, rogue, enemy = fight("withdraw")
    world.clock.expire_before(TimeKey(1, FOES, TurnPhase.START))
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 9}
    assert rogue.distance_to(enemy) == 5 + 15


def test_withdraw_at_speed_0_costs_no_die(strike: Strike) -> None:
    world, rogue, enemy = fight("withdraw")
    rogue.effects.apply(Planted(rogue, duration=Duration.until_end_of_current_turn()))
    # Half of 0 feet is nowhere to move, so 3d6 = 4 + 5 + 6.
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5, 6], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert rogue.distance_to(enemy) == 5


def test_an_effect_that_cannot_be_bought_takes_no_place(strike: Strike) -> None:
    # Huge: no Trip, so the one effect is Withdraw. 2d6 = 4 + 5, and 15 feet away.
    world, rogue, enemy = fight("trip", "withdraw", enemy=enemy_of(Size.HUGE))
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 9}
    assert not enemy.has_condition(Condition.PRONE)
    assert rogue.distance_to(enemy) == 5 + 15


def test_the_next_turn_s_sneak_attack_has_its_own_effect(strike: Strike) -> None:
    # On each turn 5 + 3 = 8, and 4 + 5 = 9 with a die forgone.
    world, rogue, enemy = fight("withdraw")
    for number in (1, 2):
        world.clock.expire_before(TimeKey(number, SEAT, TurnPhase.START))
        rogue.dispatcher.resets.turn_started(own=True)
        rogue.position = Cell(0, 0)
        struck = strike(rogue, enemy, [2, 12, 5, 4, 5], world=world)
        assert struck.parts_by_source == {WEAPON: 8, SNEAK: 9}
