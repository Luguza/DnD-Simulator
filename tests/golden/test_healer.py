"""Healer (XPHB 201): "Battle Medic. If you have a Healer's Kit, you can expend one use
of it and tend to a creature within 5 feet of yourself as a Utilize action. That
creature can expend one of its Hit Point Dice, and you then roll that die. The creature
regains a number of Hit Points equal to the roll plus your Proficiency Bonus. Healing
Rerolls. Whenever you roll a die to determine the number of Hit Points you restore with
a spell or with this feat's Battle Medic benefit, you can reroll the die if it rolls a
1, and you must use the new roll."

Everybody is level 5 with 60 hit points at most; the healer's Proficiency Bonus is +3.
The healer has five d10s and its ally five d8s.
"""

from dataclasses import dataclass
from typing import Any

import pytest
from gate_fixtures import arm, hero_of, takes
from mastery_fixtures import LATER, seated

from dndsim.apl.apl import Apl, Entry
from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import HIT_POINT_DICE, hit_point_dice
from dndsim.engine.healing import heal
from dndsim.engine.world import World
from dndsim.features.feats.healer import Healer
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory
from interaction_fixtures import creature, dummy


@dataclass(frozen=True)
class Cure:
    """Cure Wounds."""

    name: str = "cure wounds"
    level: int = 1


def fight(
    *,
    hp: int = 60,
    ally_hp: int = 40,
    cell: int = -1,
    level: int = 5,
    **chosen: str,
) -> tuple[World, Creature, Creature, Apl]:
    """The healer's turn, with so many hit points each and the ally at a cell."""
    hero = hero_of(level)
    hero.resources.add(hit_point_dice(Dice(1, 10)))
    ally = creature("Ally", cell=cell, player_character=True)
    ally.resources.add(hit_point_dice(Dice(1, 8)))
    ally.initiative = LATER
    world = seated([hero, ally], [dummy()])
    entry = Entry(Healer.ID, with_=tuple(chosen.items()), move="hold")
    policy = arm(hero, world, [entry], Healer)
    hero.economy.turn_started(hero.speed_ft)
    hero.hp, ally.hp = hp, ally_hp
    return world, hero, ally, policy


def dice(one: Creature) -> int:
    return one.resources[HIT_POINT_DICE].current


@pytest.mark.parametrize(("level", "left"), [(5, 48), (9, 49)])
def test_the_patient_s_die_and_the_healer_s_bonus(level: int, left: int) -> None:
    world, hero, ally, policy = fight(level=level)
    assert takes(world, hero, policy, 5) == Healer.ID
    # 40 + 5 + 3, or + 4 at level 9; 5 - 1 dice, and the healer's as many as its level.
    assert (ally.hp, dice(ally)) == (left, 4)
    assert dice(hero) == level
    assert not hero.economy.can_spend(ActionCost.ACTION)
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)


@pytest.mark.parametrize(
    ("again", "left"),
    [
        (6, 49),  # 40 + 6 + 3
        (1, 44),  # 40 + 1 + 3: the new roll stands
    ],
)
def test_a_1_is_rolled_again_once(again: int, left: int) -> None:
    world, hero, ally, policy = fight()
    takes(world, hero, policy, 1, again)
    assert ally.hp == left


def test_it_gets_up_an_ally_at_0() -> None:
    world, hero, ally, policy = fight(hp=20, ally_hp=0, own="first")
    takes(world, hero, policy, 2)
    # 0 + 2 + 3.
    assert (hero.hp, ally.hp) == (20, 5)


@pytest.mark.parametrize(
    ("own", "hero_hp", "ally_hp"),
    [("first", 28, 40), ("last", 20, 48)],
)
def test_the_healer_too_in_the_order_chosen(
    own: str, hero_hp: int, ally_hp: int
) -> None:
    world, hero, ally, policy = fight(hp=20, own=own)
    takes(world, hero, policy, 5)
    # 20 + 5 + 3, or 40 + 5 + 3.
    assert (hero.hp, ally.hp) == (hero_hp, ally_hp)


def test_the_one_who_needs_it_when_nobody_named_does() -> None:
    world, hero, ally, policy = fight(ally_hp=0, patient="enemies", down="False")
    takes(world, hero, policy, 2)
    # The hero is unhurt: 0 + 2 + 3.
    assert ally.hp == 5


@pytest.mark.parametrize("case", [{"cell": -2}, {"ally_hp": 60}])
def test_nobody_10_feet_away_or_unhurt(case: dict[str, Any]) -> None:
    world, hero, _, policy = fight(**case)
    assert takes(world, hero, policy) is None


def test_nobody_without_a_hit_point_die() -> None:
    world, hero, ally, policy = fight()
    ally.resources.spend(HIT_POINT_DICE, 5)
    assert takes(world, hero, policy) is None


def test_a_healing_spell_s_dice_too(scripted_rng: ScriptedRngFactory) -> None:
    _, hero, ally, _ = fight()
    rng = scripted_rng([1, 5, 4])
    heal(ally, rng=rng, dice="2d8", flat=2, healer=hero, spell=Cure())
    # 40 + 5, the 1 rolled again, + 4 + 2.
    assert ally.hp == 51
    assert rng.exhausted


def test_no_other_healing_s(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, ally, policy = fight()
    takes(world, hero, policy, 5)
    # 48, as above, + 1; and 49 + 1 by another's spell.
    heal(ally, rng=scripted_rng([1]), dice="1d8", healer=hero)
    assert ally.hp == 49
    heal(ally, rng=scripted_rng([1]), dice="1d8", healer=ally, spell=Cure())
    assert ally.hp == 50
