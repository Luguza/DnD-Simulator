"""Assassinate (XPHB 134): "Initiative. You have Advantage on Initiative rolls.
Surprising Strikes. During the first round of each combat, you have Advantage on
attack rolls against any creature that hasn't taken a turn. If your Sneak Attack hits
any target during that round, the target takes extra damage of the weapon's type equal
to your Rogue level."

The Rogue is level 5 with Dexterity 16: a rapier at +6 for 1d8 + 3 Piercing, and Sneak
Attack for 3d6. The foe has AC 15. Two d20s in a script are a roll with Advantage. The
weapon's die is rolled before Sneak Attack's.
"""

from typing import Final

import pytest
from gate_fixtures import arm
from mastery_fixtures import FOES, HERO, LATER, at

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import roll_initiative
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.assassin.assassinate import Assassinate
from dndsim.features.classes.rogue.cunning_strike import CunningStrike
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.trip import Trip
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Condition, DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import SNEAK, WEAPON, Resists, creature
from weapon_fixtures import RAPIER

ASSASSIN: Final = Assassinate.ID


def fight(
    *features: type[Feature],
    level: int = 5,
    ally: bool = False,
    rolls: tuple[int, ...] = (),
) -> tuple[World, Creature, Creature]:
    """Round 1, on the Rogue's turn, nobody else having had one."""
    rogue = creature("Rogue", dexterity=16, level=level, weapon=RAPIER)
    foe = creature("Foe", cell=1)
    rogue.initiative, foe.initiative = HERO, FOES
    world = World(rng=ScriptedRng(rolls))
    world.seat(rogue, "rogues")
    world.seat(foe, "foes")
    if ally:
        friend = creature("Friend", cell=2)
        friend.initiative = LATER
        world.seat(friend, "rogues")
    at(world, 1, HERO)
    trip = [Entry(CunningStrike.ID, with_=(("trip", "1"),))]
    arm(rogue, world, trip if Trip in features else [], *features)
    return world, rogue, foe


def test_advantage_and_the_level_on_a_sneak_attack(strike: Strike) -> None:
    _, rogue, foe = fight(SneakAttack, Assassinate)
    struck = strike(rogue, foe, [2, 12, 5, 1, 2, 4])
    # max(2, 12) + 6 = 18 hits. 5 + 3 = 8, 1 + 2 + 4 = 7, and level 5.
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 7, ASSASSIN: 5}
    assert struck.damage_dealt == 20


def test_a_critical_hit_leaves_the_level_alone(strike: Strike) -> None:
    _, rogue, foe = fight(SneakAttack, Assassinate)
    struck = strike(rogue, foe, [20, 4, 5, 6, 1, 1, 1, 2, 2, 2])
    # 5 + 6 + 3 = 14 of 2d8, 1 + 1 + 1 + 2 + 2 + 2 = 9 of 6d6, and 5 once.
    assert struck.parts_by_source == {WEAPON: 14, SNEAK: 9, ASSASSIN: 5}


def test_no_advantage_once_the_target_has_taken_a_turn(strike: Strike) -> None:
    world, rogue, foe = fight(SneakAttack, Assassinate, ally=True)
    world.turn_begun(foe)
    # One d20, 9 + 6 = 15. The ally beside it allows the Sneak Attack, and it is
    # still the first round: 5 + 3 = 8, 1 + 2 + 4 = 7, and 5.
    struck = strike(rogue, foe, [9, 5, 1, 2, 4])
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 7, ASSASSIN: 5}


def test_neither_after_the_first_round(strike: Strike) -> None:
    world, rogue, foe = fight(SneakAttack, Assassinate, ally=True)
    at(world, 2, HERO)
    # The foe has taken no turn, and one d20 is rolled all the same: 9 + 6 = 15.
    # 5 + 3 = 8 and 1 + 2 + 4 = 7.
    assert not foe.has_taken_turn
    struck = strike(rogue, foe, [9, 5, 1, 2, 4])
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 7}


def test_no_extra_damage_without_a_sneak_attack(strike: Strike) -> None:
    world, rogue, foe = fight(SneakAttack, Assassinate)
    # The second hit of the turn, with Advantage: max(12, 2) + 6 = 18. 5 + 3 = 8.
    strike(rogue, foe, [2, 12, 5, 1, 2, 4])
    assert strike(rogue, foe, [12, 2, 5]).parts_by_source == {WEAPON: 8}
    # Nor on one that could be none: no Advantage, and no ally.
    at(world, 1, HERO)
    world.turn_begun(foe)
    assert strike(rogue, foe, [9, 5]).parts_by_source == {WEAPON: 8}


def test_a_miss_deals_nothing(strike: Strike) -> None:
    _, rogue, foe = fight(SneakAttack, Assassinate)
    # max(2, 8) + 6 = 14.
    struck = strike(rogue, foe, [2, 8])
    assert (struck.outcome, struck.damage_dealt) == (Outcome.MISS, 0)


def test_again_with_the_sneak_attack_of_another_s_turn(strike: Strike) -> None:
    world, rogue, foe = fight(SneakAttack, Assassinate, ally=True)
    strike(rogue, foe, [2, 12, 5, 1, 2, 4])
    at(world, 1, FOES)
    world.turn_begun(foe)
    # "any target during that round": 5 + 3 = 8, 1 + 1 + 1 = 3, and 5 again.
    struck = strike(rogue, foe, [9, 5, 1, 1, 1], opportunity=True)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 3, ASSASSIN: 5}


@pytest.mark.parametrize(
    "features",
    [
        (SneakAttack, CunningStrike, Trip, Assassinate),
        (Assassinate, SneakAttack, CunningStrike, Trip),
    ],
)
def test_a_die_given_up_for_cunning_strike_costs_none_of_it(
    strike: Strike, features: tuple[type[Feature], ...]
) -> None:
    # A 1 on the save against Trip fails.
    _, rogue, foe = fight(*features, rolls=(1,))
    struck = strike(rogue, foe, [2, 12, 5, 1, 2])
    # 5 + 3 = 8, 1 + 2 = 3 of 2d6, and 5.
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 3, ASSASSIN: 5}
    assert foe.has_condition(Condition.PRONE)


@pytest.mark.parametrize(
    ("level", "sneak", "extra"),
    # "equal to your Rogue level", beside 2d6 and 6d6.
    [(3, [1, 2], 3), (11, [1, 2, 1, 1, 1, 1], 11)],
)
def test_it_is_the_rogue_s_level(
    strike: Strike, level: int, sneak: list[int], extra: int
) -> None:
    _, rogue, foe = fight(SneakAttack, Assassinate, level=level)
    struck = strike(rogue, foe, [2, 12, 5, *sneak])
    assert struck.parts_by_source[ASSASSIN] == extra


def test_it_is_of_the_weapon_s_type(strike: Strike) -> None:
    _, rogue, foe = fight(SneakAttack, Assassinate)
    foe.attach(Resists(foe, DamageType.PIERCING))
    # All of 8 + 7 + 5 = 20 is Piercing, and half of it is 10.
    assert strike(rogue, foe, [2, 12, 5, 1, 2, 4]).damage_dealt == 10


def test_advantage_on_initiative() -> None:
    _, rogue, _ = fight(Assassinate)
    # max(4, 11) + 3 = 14; the last draw is the tiebreak's.
    rng = ScriptedRng([4, 11, 1])
    assert roll_initiative(rogue, rng=rng).initiative == 14
    assert rng.exhausted


def test_the_profile() -> None:
    assert Assassinate.BUFF_PROFILE is not None
    profile = Assassinate.BUFF_PROFILE.of(Assassinate(creature("Rogue")))
    assert profile == Perturbation(advantage=True)
