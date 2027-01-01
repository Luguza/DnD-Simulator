"""Physician's Touch (XPHB 104): "When you use Hand of Harm on a creature, you can also
give that creature the Poisoned condition until the end of your next turn. When you use
Hand of Healing, you can also end one of the following conditions on the creature you
heal: Blinded, Deafened, Paralyzed, Poisoned, or Stunned."

The Monk of `monk_fixtures.py` hits AC 15 with a 12 and has five Focus Points; a use of
either hand rolls 1d8 + 2, Hand of Harm's on the world's script.
"""

from typing import Any

import pytest

from dndsim.conditions.deafened import Deafened
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.poisoned import Poisoned
from dndsim.conditions.stunned import Stunned
from dndsim.core.geometry import Cell
from dndsim.core.timeline import Duration, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.world import World
from dndsim.features.classes.monk.mercy.hand_of_harm import HandOfHarm
from dndsim.features.classes.monk.mercy.hand_of_healing import HandOfHealing
from dndsim.features.classes.monk.mercy.physicians_touch import PhysiciansTouch
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Condition, Outcome
from golden_harness import Strike
from monk_fixtures import ALLIES, HERO, begin, fight, one, points, take

POISONED = Condition.POISONED


def punch(strike: Strike, hero: Creature, foe: Creature) -> None:
    strike(hero, foe, [12], weapon=UNARMED_STRIKE)


def test_hand_of_harm_poisons_until_the_end_of_the_next_turn(strike: Strike) -> None:
    world, hero, foe = fight(HandOfHarm, PhysiciansTouch, rolls=[5])
    punch(strike, hero, foe)
    assert foe.has_condition(POISONED)
    begin(world, foe, 1)
    # Disadvantage: the lower of 19 and 9, + 3 = 12, misses AC 13.
    assert strike(foe, hero, [19, 9], weapon=UNARMED_STRIKE).outcome is Outcome.MISS
    begin(world, hero, 2)
    assert foe.has_condition(POISONED)
    world.clock.expire_after(TimeKey(2, HERO, TurnPhase.END))
    assert not foe.has_condition(POISONED)


def test_not_without_hand_of_harm(strike: Strike) -> None:
    _, hero, foe = fight(HandOfHarm, PhysiciansTouch)
    hero.resources.spend("monk.monks_focus", 5)
    punch(strike, hero, foe)
    assert not foe.has_condition(POISONED)


def test_nor_hand_of_harm_without_it(strike: Strike) -> None:
    _, hero, foe = fight(HandOfHarm, rolls=[5])
    punch(strike, hero, foe)
    assert not foe.has_condition(POISONED)


def ailing(*features: Any, hp: int = 60) -> tuple[World, Creature, Creature]:
    """An ally that is Poisoned, Stunned and Frightened."""
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    world, hero, foe = fight(HandOfHealing, *features, allies=[ally])
    ally.hp = hp
    for condition in (Poisoned, Stunned, Frightened):
        ally.effects.apply(condition(ally, caster=foe))
    return world, hero, ally


@pytest.mark.parametrize(
    ("cure", "ended"),
    [("poisoned", Condition.POISONED), ("blinded", Condition.STUNNED)],
)
def test_hand_of_healing_ends_one_condition(cure: str, ended: Condition) -> None:
    world, hero, ally = ailing(PhysiciansTouch, hp=40)
    assert take(world, hero, HandOfHealing.ID, [5], cure=cure)
    # 40 + 5 + 2.
    assert ally.hp == 47
    rest = {Condition.POISONED, Condition.STUNNED, Condition.FRIGHTENED} - {ended}
    assert {each for each in rest if ally.has_condition(each)} == rest
    assert not ally.has_condition(ended)


def test_also_of_one_that_lacks_no_hit_points() -> None:
    world, hero, ally = ailing(PhysiciansTouch)
    assert take(world, hero, HandOfHealing.ID, [5])
    assert not ally.has_condition(Condition.STUNNED)
    # No more than its 60, and 5 - 1.
    assert (ally.hp, points(hero)) == (60, 4)


def test_not_without_it() -> None:
    world, hero, ally = ailing()
    assert not take(world, hero, HandOfHealing.ID)
    ally.hp = 40
    assert take(world, hero, HandOfHealing.ID, [5])
    assert ally.has_condition(Condition.STUNNED)


def test_nor_for_another_condition() -> None:
    ally = one("Ally", cell=Cell(-1, 0), seat=ALLIES)
    world, hero, foe = fight(HandOfHealing, PhysiciansTouch, allies=[ally])
    ally.effects.apply(Frightened(ally, caster=foe))
    assert not take(world, hero, HandOfHealing.ID)
    ally.effects.apply(Deafened(ally))
    assert take(world, hero, HandOfHealing.ID, [5])
    assert ally.has_condition(Condition.FRIGHTENED)
    assert not ally.has_condition(Condition.DEAFENED)


def test_the_profile() -> None:
    _, hero, _ = fight()
    assert PhysiciansTouch.DEBUFF_PROFILE.of(PhysiciansTouch(hero)) == Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.until_end_of_next_turn_of(HERO),
    )
