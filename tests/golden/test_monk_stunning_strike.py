"""Stunning Strike (XPHB 103): "Once per turn when you hit a creature with a Monk weapon
or an Unarmed Strike, you can expend 1 Focus Point to attempt a stunning strike. The
target must make a Constitution saving throw. On a failed save, the target has the
Stunned condition until the start of your next turn. On a successful save, the target's
Speed is halved until the start of your next turn, and the next attack roll made against
the target before then has Advantage."

The Monk of `monk_fixtures.py` has five Focus Points and a DC of 8 + 2 + 3 = 13, which
the foe's d20 alone is held to, on the world's script. Its Unarmed Strike is at +3, for
1, so a 12 hits AC 15; a Shortsword is at +6, for 1d6 + 3.
"""

from collections.abc import Iterable
from typing import Any

import pytest

from dndsim.conditions.stunned import Stunned
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.world import World
from dndsim.features.classes.monk.stunning_strike import StunningStrike
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Condition, Outcome
from golden_harness import Strike
from monk_fixtures import ALLIES, HERO, begin, fight, monk, one, points
from weapon_fixtures import LONGSWORD, QUARTERSTAFF, SHORTSWORD

STUNNED = Condition.STUNNED


def stunning(
    rolls: Iterable[int] = (), **more: Any
) -> tuple[World, Creature, Creature]:
    return fight(StunningStrike, rolls=rolls, **more)


def punch(strike: Strike, hero: Creature, foe: Creature, *faces: int) -> Outcome | None:
    return strike(hero, foe, faces, weapon=UNARMED_STRIKE).outcome


def test_a_failed_save_stuns_until_the_monk_s_next_turn(strike: Strike) -> None:
    world, hero, foe = stunning([12])
    punch(strike, hero, foe, 12)
    assert foe.has_condition(STUNNED)
    # 5 - 1.
    assert points(hero) == 4
    begin(world, foe, 1)
    assert foe.has_condition(STUNNED)
    begin(world, hero, 2)
    assert not foe.has_condition(STUNNED)
    # None of what a success leaves: 30 feet.
    assert foe.speed_ft == 30


def test_a_successful_save_halves_speed_until_then(strike: Strike) -> None:
    world, hero, foe = stunning([13])
    punch(strike, hero, foe, 12)
    assert not foe.has_condition(STUNNED)
    # 30 // 2, and the point is spent all the same: 5 - 1.
    assert (foe.speed_ft, points(hero)) == (15, 4)
    begin(world, foe, 1)
    assert foe.speed_ft == 15
    begin(world, hero, 2)
    assert foe.speed_ft == 30


def test_and_gives_the_next_attack_of_anybody_s_advantage(strike: Strike) -> None:
    ally = one("Ally", seat=ALLIES)
    _, hero, foe = stunning([13], allies=[ally])
    punch(strike, hero, foe, 12)
    # The better of 3 and 11: 11 + 3 = 14 misses, and uses it up.
    assert punch(strike, ally, foe, 3, 11) is Outcome.MISS
    assert punch(strike, ally, foe, 12) is Outcome.HIT
    # The Speed is halved all the same.
    assert foe.speed_ft == 15


def test_the_advantage_is_gone_with_the_monk_s_next_turn(strike: Strike) -> None:
    world, hero, foe = stunning([13])
    punch(strike, hero, foe, 12)
    begin(world, hero, 2)
    # One d20: 11 + 3 = 14 misses.
    assert punch(strike, hero, foe, 11) is Outcome.MISS


def test_once_a_turn_and_again_on_another_s(strike: Strike) -> None:
    world, hero, foe = stunning([13, 13])
    punch(strike, hero, foe, 12)
    # The Advantage of the first, and no second point.
    punch(strike, hero, foe, 12, 2)
    assert points(hero) == 4  # 5 - 1
    begin(world, foe, 1)
    punch(strike, hero, foe, 12)
    assert points(hero) == 3  # 5 - 2


def test_not_on_one_it_has_stunned(strike: Strike) -> None:
    world, hero, foe = stunning([12])
    punch(strike, hero, foe, 12)
    begin(world, foe, 1)
    # Advantage against a Stunned creature, and no second save.
    punch(strike, hero, foe, 12, 2)
    # 5 - 1.
    assert points(hero) == 4


def test_on_one_another_has_stunned(strike: Strike) -> None:
    ally = one("Ally", seat=ALLIES)
    _, hero, foe = stunning([13], allies=[ally])
    foe.effects.apply(Stunned(foe, caster=ally))
    punch(strike, hero, foe, 12, 2)
    # 5 - 1.
    assert points(hero) == 4


@pytest.mark.parametrize(
    ("weapon", "faces", "left"),
    [
        (SHORTSWORD, [9, 1], 4),  # 5 - 1
        (QUARTERSTAFF, [12, 1], 4),  # 5 - 1
        (LONGSWORD, [12, 1], 5),  # Martial, and not Light.
    ],
)
def test_with_a_monk_weapon_and_no_other(
    strike: Strike, weapon: Weapon, faces: list[int], left: int
) -> None:
    rolls = [12] if left == 4 else []
    _, hero, foe = stunning(rolls, hero=monk(weapon=weapon))
    strike(hero, foe, faces)
    assert points(hero) == left
    assert foe.has_condition(STUNNED) is (left == 4)


def test_an_unarmed_strike_whatever_else_it_holds(strike: Strike) -> None:
    _, hero, foe = stunning([12], hero=monk(weapon=LONGSWORD, shield=True))
    punch(strike, hero, foe, 12)
    assert foe.has_condition(STUNNED)


@pytest.mark.parametrize("case", ["miss", "no point", "declined"])
def test_nothing_is_spent_otherwise(strike: Strike, case: str) -> None:
    _, hero, foe = stunning(entries=[] if case == "declined" else None)
    if case == "no point":
        hero.resources.spend("monk.monks_focus", 5)
    before = points(hero)
    # 11 + 3 = 14 misses, and 12 hits.
    punch(strike, hero, foe, 11 if case == "miss" else 12)
    assert points(hero) == before
    assert not foe.has_condition(STUNNED)
    # 30, not halved.
    assert foe.speed_ft == 30


def test_the_profile() -> None:
    _, hero, _ = fight()
    # 8 + 2 + 3 = 13.
    assert StunningStrike.DEBUFF_PROFILE.of(StunningStrike(hero)) == Perturbation(
        action_denied=True,
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
        save=Save(Ability.CONSTITUTION, 13),
    )
