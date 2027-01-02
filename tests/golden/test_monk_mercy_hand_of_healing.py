"""Hand of Healing (XPHB 104): "As a Magic action, you can expend 1 Focus Point to touch
a creature and restore a number of Hit Points equal to a roll of your Martial Arts die
plus your Wisdom modifier. When you use your Flurry of Blows, you can replace one of the
Unarmed Strikes with a use of this feature without expending a Focus Point for the
healing."

The Monk of `monk_fixtures.py` has a d8, +2 from Wisdom and five Focus Points, and hits
AC 15 with a 12, for 1. Everybody has 60 hit points at most.
"""

from typing import Any

import pytest

from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.engine.world import World
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.heightened_focus import HeightenedFocus
from dndsim.features.classes.monk.mercy.hand_of_healing import HandOfHealing
from dndsim.features.classes.monk.mercy.lay_hand import HealingFlurry, LayHand
from dndsim.rules.enums import ActionCost, Condition, DamageType
from monk_fixtures import ALLIES, fight, monk, one, points, take

BEHIND = Cell(-1, 0)


def tending(
    *features: Any, ally_hp: int = 40, cell: Cell = BEHIND, **more: Any
) -> tuple[World, Creature, Creature, Creature]:
    ally = one("Ally", cell=cell, seat=ALLIES)
    world, hero, foe = fight(HandOfHealing, *features, allies=[ally], **more)
    ally.hp = ally_hp
    return world, hero, ally, foe


def test_the_action_heals_for_a_point() -> None:
    world, hero, ally, _ = tending()
    assert take(world, hero, LayHand.ID, [5])
    # 40 + 5 + 2, and 5 - 1.
    assert (ally.hp, points(hero)) == (47, 4)
    assert not hero.economy.can_spend(ActionCost.ACTION)
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)


@pytest.mark.parametrize("how", [{}, {"down": "False", "patient": "allies.down"}])
def test_it_gets_up_an_ally_at_0(how: dict[str, str]) -> None:
    ally = one("Ally", cell=BEHIND, seat=ALLIES, player_character=True)
    world, hero, _ = fight(HandOfHealing, allies=[ally])
    hero.hp = 20
    resolve_damage(ally, {DamageType.FORCE: 60}, rng=ScriptedRng([]))
    assert ally.has_condition(Condition.UNCONSCIOUS)
    assert take(world, hero, LayHand.ID, [1], **how)
    # 1 + 2.
    assert ally.hp == 3
    assert not ally.has_condition(Condition.UNCONSCIOUS)


@pytest.mark.parametrize(
    ("own", "hero_hp", "ally_hp"),
    [("first", 27, 40), ("last", 20, 47), ("never", 20, 47)],
)
def test_the_monk_too_in_the_order_chosen(own: str, hero_hp: int, ally_hp: int) -> None:
    world, hero, ally, _ = tending()
    hero.hp = 20
    take(world, hero, LayHand.ID, [5], own=own)
    # 20 + 7, or 40 + 7.
    assert (hero.hp, ally.hp) == (hero_hp, ally_hp)


def test_one_out_of_its_touch_is_passed_over() -> None:
    world, hero, ally, _ = tending(cell=Cell(-2, 0))
    assert not take(world, hero, LayHand.ID)
    hero.hp = 20
    take(world, hero, LayHand.ID, [5])
    # 20 + 7.
    assert (hero.hp, ally.hp) == (27, 40)


def test_nobody_needs_it() -> None:
    world, hero, _, foe = tending(ally_hp=60)
    foe.hp = 20
    assert not take(world, hero, LayHand.ID)


def test_the_point_is_kept_when_nobody_chosen_does() -> None:
    world, hero, ally, foe = tending(ally_hp=60)
    hero.hp = foe.hp = 20
    assert take(world, hero, LayHand.ID, patient="enemies", own="never")
    # None of the five.
    assert (hero.hp, foe.hp, points(hero)) == (20, 20, 5)


def test_not_without_a_point() -> None:
    world, hero, _, _ = tending(FlurryOfBlows)
    hero.resources.spend("monk.monks_focus", 5)
    assert not take(world, hero, LayHand.ID)
    assert not take(world, hero, HealingFlurry.ID)


@pytest.mark.parametrize("heals", ["1", "2"])
def test_it_replaces_one_strike_of_a_flurry(heals: str) -> None:
    world, hero, ally, foe = tending(FlurryOfBlows)
    assert take(world, hero, HealingFlurry.ID, [5, 12], heals=heals)
    # 40 + 7, 60 - 1, and 5 - 1 for the Flurry alone.
    assert (ally.hp, foe.hp, points(hero)) == (47, 59, 4)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_heightened_focus_adds_its_strike() -> None:
    features = (FlurryOfBlows, HeightenedFocus)
    world, hero, ally, foe = tending(*features, hero=monk(level=10))
    take(world, hero, HealingFlurry.ID, [5, 12, 12])
    # 40 + 7, and 60 - 1 - 1.
    assert (ally.hp, foe.hp) == (47, 58)


def test_with_no_enemy_near_it_is_the_healing_alone() -> None:
    world, hero, ally, _ = tending(FlurryOfBlows, foes=[one("Foe", cell=Cell(9, 0))])
    assert take(world, hero, HealingFlurry.ID, [5])
    # 40 + 7, and 5 - 1.
    assert (ally.hp, points(hero)) == (47, 4)
    hero.economy.turn_started(hero.speed_ft)
    # Nobody to heal and nobody to strike: 4 still.
    assert take(world, hero, HealingFlurry.ID, patient="allies.within(0)")
    assert points(hero) == 4


def test_a_strike_when_nobody_chosen_needs_it() -> None:
    world, hero, ally, foe = tending(FlurryOfBlows)
    take(world, hero, HealingFlurry.ID, [12, 12], patient="allies.within(0)")
    # 60 - 1 - 1.
    assert (ally.hp, foe.hp) == (40, 58)
