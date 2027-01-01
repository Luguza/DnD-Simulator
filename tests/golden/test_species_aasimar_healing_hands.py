"""Healing Hands (XPHB 186): "As a Magic action, you touch a creature and roll a number
of d4s equal to your Proficiency Bonus. The creature regains a number of Hit Points
equal to the total rolled. Once you use this trait, you can't use it again until you
finish a Long Rest."

Everybody has 60 hit points at most. At level 5 the Proficiency Bonus is +3.
"""

import pytest

from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.engine.world import World
from dndsim.features.species.aasimar.healing_hands import HealingHands
from dndsim.rules.enums import ActionCost, Condition, DamageType, RecoveryTrigger
from monk_fixtures import ALLIES, fight, monk, one, take

ID = HealingHands.ID


def tending(
    *, ally_hp: int = 40, cells: int = 1, level: int = 5
) -> tuple[World, Creature, Creature]:
    """The Aasimar and an ally so many cells from it."""
    ally = one("Ally", cell=Cell(-cells, 0), seat=ALLIES, player_character=True)
    world, hero, _ = fight(HealingHands, hero=monk(level=level), allies=[ally])
    ally.hp = ally_hp
    return world, hero, ally


def uses(hero: Creature) -> int:
    return hero.resources[ID].current


def test_a_d4_for_each_point_of_proficiency() -> None:
    world, hero, ally = tending()
    assert take(world, hero, ID, [1, 3, 4])
    # 40 + 1 + 3 + 4.
    assert (ally.hp, uses(hero)) == (48, 0)
    assert not hero.economy.can_spend(ActionCost.ACTION)
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_four_dice_at_level_9() -> None:
    world, hero, ally = tending(level=9)
    take(world, hero, ID, [1, 3, 4, 2])
    # 40 + 1 + 3 + 4 + 2, for a Proficiency Bonus of +4.
    assert ally.hp == 50


def test_once_until_a_long_rest() -> None:
    world, hero, ally = tending()
    take(world, hero, ID, [1, 1, 1])
    hero.economy.turn_started(hero.speed_ft)
    assert not take(world, hero, ID)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not take(world, hero, ID)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert take(world, hero, ID, [1, 1, 1])
    # 40 + 3 + 3.
    assert ally.hp == 46


@pytest.mark.parametrize(
    ("own", "hero_hp", "ally_hp"),
    [("first", 28, 40), ("last", 20, 48), ("never", 20, 48)],
)
def test_its_owner_too_in_the_order_chosen(
    own: str, hero_hp: int, ally_hp: int
) -> None:
    world, hero, ally = tending()
    hero.hp = 20
    take(world, hero, ID, [1, 3, 4], own=own)
    # 20 + 8, or 40 + 8.
    assert (hero.hp, ally.hp) == (hero_hp, ally_hp)


def test_it_gets_up_an_ally_at_0() -> None:
    world, hero, ally = tending(ally_hp=60)
    hero.hp = 20
    resolve_damage(ally, {DamageType.FORCE: 60}, rng=ScriptedRng([]))
    assert ally.has_condition(Condition.UNCONSCIOUS)
    take(world, hero, ID, [1, 1, 1], own="first")
    # 0 + 3.
    assert ally.hp == 3
    assert not ally.has_condition(Condition.UNCONSCIOUS)


def test_a_touch_reaches_5_feet() -> None:
    world, hero, ally = tending(cells=2)
    assert not take(world, hero, ID)
    hero.hp = 20
    take(world, hero, ID, [1, 3, 4])
    # 20 + 8.
    assert (hero.hp, ally.hp) == (28, 40)


def test_the_use_is_kept_when_nobody_chosen_needs_it() -> None:
    world, hero, _ = tending(ally_hp=60)
    assert not take(world, hero, ID)
    hero.hp = 20
    take(world, hero, ID, own="never")
    # Its 20 still, and the one use.
    assert (hero.hp, uses(hero)) == (20, 1)
