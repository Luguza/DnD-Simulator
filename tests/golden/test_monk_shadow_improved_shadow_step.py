"""Improved Shadow Step (XPHB 105): "When you use your Shadow Step, you can expend 1
Focus Point to remove the requirement that you must start and end in Dim Light or
Darkness for that use of the feature. As part of this Bonus Action, you can make an
Unarmed Strike immediately after you teleport." Shadow Step: "you can use a Bonus Action
to teleport up to 60 feet to an unoccupied space you can see. You then have Advantage on
the next melee attack you make before the end of the current turn."

The Monk of `monk_fixtures.py` at level 11: proficiency +4, so an 11 hits AC 15, for 1;
eleven Focus Points, and a DC of 8 + 0 + 4 = 12 for a Shove.
"""

import pytest
from gate_fixtures import Watch

from dndsim.conditions.blinded import Blinded
from dndsim.core.geometry import Cell
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.monk.shadow.improved_shadow_step import (
    ImprovedShadowStep,
)
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, Condition, Outcome, Size
from golden_harness import Strike
from monk_fixtures import ALLIES, HERO, fight, monk, one, points, take
from weapon_fixtures import LONGBOW

ID = ImprovedShadowStep.ID


def test_a_teleport_and_a_strike_with_advantage() -> None:
    foe, guard = one("Foe", cell=Cell(10, 0)), one("Guard", cell=Cell(0, 1))
    world, hero, _ = fight(ImprovedShadowStep, hero=monk(level=11), foes=[foe, guard])
    watch = Watch(guard)
    guard.attach(watch)
    # The better of 2 and 11.
    assert take(world, hero, ID, [2, 11], beside="farthest of enemies")
    # 50 feet off, less 5: the near side.
    assert hero.position.x == 9
    assert hero.distance_to(foe) == 5
    # 60 - 1, and 11 - 1.
    assert (foe.hp, points(hero)) == (59, 10)
    # It walks nowhere: nobody may answer, and all its 30 feet are left.
    assert (watch.offers, hero.economy.movement_ft) == (0, 30)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_the_strike_uses_the_advantage_up(strike: Strike) -> None:
    world, hero, foe = fight(ImprovedShadowStep, hero=monk(level=11))
    # Both miss.
    take(world, hero, ID, [2, 10])
    # One d20: 10 + 4 = 14 misses.
    struck = strike(hero, foe, [10], weapon=UNARMED_STRIKE)
    assert struck.outcome is Outcome.MISS


def test_a_shove_leaves_it_for_the_next_melee_attack(strike: Strike) -> None:
    hero = monk(level=11, weapon=LONGBOW, ammunition={"arrow": 9})
    far = one("Far", cell=Cell(20, 0))
    world, _, foe = fight(ImprovedShadowStep, hero=hero, foes=[one("Foe"), far])
    # 11 fails against 12.
    take(world, hero, ID, [11], option="shove_prone")
    assert foe.has_condition(Condition.PRONE)
    foe.effects.remove(next(iter(foe.effects)))
    # A ranged attack beside an enemy has Disadvantage, and takes nothing of it.
    strike(hero, far, [1, 1], world=world)
    struck = strike(hero, foe, [2, 11], weapon=UNARMED_STRIKE)
    assert struck.outcome is Outcome.HIT


def test_only_until_the_end_of_the_turn(strike: Strike) -> None:
    world, hero, foe = fight(ImprovedShadowStep, hero=monk(level=11))
    take(world, hero, ID, [11], option="shove_prone", target="enemies")
    foe.effects.remove(next(iter(foe.effects)))
    world.clock.expire_after(TimeKey(1, HERO, TurnPhase.END))
    # One d20: 10 + 4 = 14 misses.
    struck = strike(hero, foe, [10], weapon=UNARMED_STRIKE)
    assert struck.outcome is Outcome.MISS


def test_beside_whom_it_chose() -> None:
    ally = one("Ally", cell=Cell(0, 8), seat=ALLIES)
    world, hero, foe = fight(
        ImprovedShadowStep, hero=monk(level=11), allies=[ally], foes=[one("Foe")]
    )
    # Nobody to strike there, so no d20 is rolled.
    take(world, hero, ID, beside="allies")
    assert hero.distance_to(ally) == 5
    assert (foe.hp, points(hero)) == (60, 10)  # 11 - 1


def test_beside_another_when_it_cannot_reach_the_first() -> None:
    # 70 feet off, so 65 to its near side.
    far, near = one("Far", cell=Cell(14, 0)), one("Near", cell=Cell(0, 13))
    world, hero, _ = fight(ImprovedShadowStep, hero=monk(level=11), foes=[far, near])
    take(world, hero, ID, [1, 1], beside="first of enemies")
    # 65 feet off, so 60.
    assert hero.position.y == 12
    assert hero.distance_to(near) == 5


def test_not_when_nobody_can_be_reached() -> None:
    far = one("Far", cell=Cell(14, 0))
    world, hero, _ = fight(ImprovedShadowStep, hero=monk(level=11), foes=[far])
    assert not take(world, hero, ID)


def test_nor_while_blinded_or_without_a_point() -> None:
    world, hero, _ = fight(ImprovedShadowStep, hero=monk(level=11))
    blinded = hero.effects.apply(Blinded(hero))
    assert blinded is not None
    assert not take(world, hero, ID)
    hero.effects.remove(blinded)
    hero.resources.spend("monk.monks_focus", 11)
    assert not take(world, hero, ID)


def test_with_blindsight_it_sees_as_far_as_that() -> None:
    foes = [one("Foe", cell=Cell(4, 0))]
    world, hero, foe = fight(ImprovedShadowStep, hero=monk(level=11), foes=foes)
    hero.effects.apply(Blinded(hero))
    hero.blindsight_ft = 10
    # Its near side is 15 feet off.
    assert not take(world, hero, ID)
    hero.blindsight_ft = 15
    # Blinded gives Disadvantage, which the Advantage cancels.
    assert take(world, hero, ID, [11])
    # 60 - 1.
    assert foe.hp == 59


@pytest.mark.parametrize("size", [Size.LARGE, Size.HUGE])
def test_beside_a_larger_creature(size: Size) -> None:
    foes = [one("Foe", cell=Cell(6, -1), size=size)]
    world, hero, foe = fight(ImprovedShadowStep, hero=monk(level=11), foes=foes)
    take(world, hero, ID, [1, 1])
    # Its west side is at 6, so the space beside it at 6 - 1.
    assert hero.distance_to(foe) == 5
    assert hero.position.x == 5


def test_the_profile() -> None:
    _, hero, _ = fight()
    # One strike more.
    feature = ImprovedShadowStep(hero)
    assert ImprovedShadowStep.BUFF_PROFILE.of(feature) == Perturbation(extra_attacks=1)
