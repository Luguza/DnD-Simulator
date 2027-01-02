"""Telekinetic (XPHB 208): "As a Bonus Action, you can telekinetically shove one
creature you can see within 30 feet of yourself. When you do so, the target must succeed
on a Strength saving throw (DC 8 plus the ability modifier of the score increased by
this feat and your Proficiency Bonus) or be moved 5 feet toward or away from you."

The hero is level 5 with Intelligence 16, the score increased: DC 8 + 3 + 3 = 14. The
foe saves with the d20 alone.
"""

import pytest
from mastery_fixtures import HERO
from psi_fixtures import one, seated

from dndsim.apl.apl import Apl, Entry
from dndsim.conditions.invisible import Invisible
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.feats.telekinetic import Telekinetic
from dndsim.rules.enums import Ability, ActionCost


def fight(
    *, cell: int = 3, raised: Ability = Ability.INTELLIGENCE
) -> tuple[World, Creature, Creature]:
    """The hero at 0, on its turn, and the foe."""
    hero = one("Hero", seat=HERO, intelligence=16)
    foe = one("Foe", cell=cell)
    world = seated([hero], [foe])
    hero.attach(Telekinetic(hero, raised=raised))
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def shove(world: World, hero: Creature, *faces: int, **chosen: str) -> bool:
    """Have a policy shove if it can, rolling every one of `faces`; whether it
    could."""
    policy = Apl(
        [Entry(Telekinetic.ID, with_=tuple(chosen.items()), move="hold")],
        actions=[Telekinetic.ID],
        params={Telekinetic.ID: Telekinetic.PARAMS},
    ).bind(hero, world)
    command = policy.choose(hero, offers(world, hero))
    if command is None:
        return False
    rng = ScriptedRng(faces)
    command.execute(rng=rng)
    assert rng.exhausted
    return True


@pytest.mark.parametrize(
    ("d20", "way", "stands"),
    [
        # From 3 squares off: one farther, one nearer, and none on a save.
        (13, "away", 4),
        (13, "toward", 2),
        (14, "away", 3),
    ],
)
def test_a_strength_save_against_14_or_moved_5_feet(
    d20: int, way: str, stands: int
) -> None:
    world, hero, foe = fight()
    assert shove(world, hero, d20, way=way)
    assert foe.position == Cell(stands, 0)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert not shove(world, hero)


def test_the_dc_is_of_the_ability_increased() -> None:
    world, hero, foe = fight(raised=Ability.WISDOM)
    # 8 + 0 + 3 = 11: an 11 saves, and it stays 3 squares off.
    shove(world, hero, 11)
    assert foe.position == Cell(3, 0)


def test_the_target_adds_its_strength() -> None:
    world, hero, _ = fight()
    brute = one("Brute", cell=2, strength=16)
    world.seat(brute, "foes")
    # The nearest enemy: 11 + 3 = 14 saves, and it stays 2 squares off.
    shove(world, hero, 11)
    assert brute.position == Cell(2, 0)


@pytest.mark.parametrize(
    ("cell", "able"),
    [
        # 30 feet, and 35.
        (6, True),
        (7, False),
    ],
)
def test_within_30_feet(cell: int, able: bool) -> None:
    world, hero, _ = fight(cell=cell)
    assert shove(world, hero, *([20] if able else [])) is able


def test_only_a_creature_in_sight() -> None:
    world, hero, foe = fight()
    foe.effects.apply(Invisible(foe))
    assert not shove(world, hero)


def test_an_ally_can_be_chosen_and_one_creature_is_shoved() -> None:
    world, hero, foe = fight()
    allies = [one("Near", cell=-2), one("Far", cell=-4)]
    for ally in allies:
        world.seat(ally, "heroes")
    # One save, and the first alone goes a square farther.
    shove(world, hero, 13, creature="allies")
    assert [ally.position for ally in allies] == [Cell(-3, 0), Cell(-4, 0)]
    assert foe.position == Cell(3, 0)


def test_the_nearest_enemy_in_sight_behind_one_that_is_not() -> None:
    world, hero, foe = fight(cell=2)
    foe.effects.apply(Invisible(foe))
    behind = one("Behind", cell=4)
    world.seat(behind, "foes")
    # 13 fails against 14: 4 squares off, and one farther.
    assert shove(world, hero, 13)
    assert behind.position == Cell(5, 0)
    assert foe.position == Cell(2, 0)


def test_an_ally_alone_within_30_feet_does_not_cost_the_bonus_action() -> None:
    # The foe is 60 feet off, and the ally 10.
    world, hero, _ = fight(cell=12)
    world.seat(one("Ally", cell=-2), "heroes")
    assert not shove(world, hero)
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)
