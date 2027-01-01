"""Breath Weapon (XPHB 187): "When you take the Attack action on your turn, you can
replace one of your attacks with an exhalation of magical energy in either a 15-foot
Cone or a 30-foot Line that is 5 feet wide (choose the shape each time). Each creature
in that area must make a Dexterity saving throw (DC 8 plus your Constitution modifier
and Proficiency Bonus). On a failed save, a creature takes 1d10 damage of the type
determined by your Draconic Ancestry trait. On a successful save, a creature takes half
as much damage. This damage increases by 1d10 when you reach character levels 5 (2d10),
11 (3d10), and 17 (4d10). You can use this Breath Weapon a number of times equal to your
Proficiency Bonus, and you regain all expended uses when you finish a Long Rest." Red:
Fire. White: Cold.

The Dragonborn is level 5 unless told otherwise, with Constitution 16: proficiency +3
and a DC of 8 + 3 + 3 = 14, which the d20 of the others is held to alone. Everybody has
60 hit points. The saves are rolled in the order of seating, allies first, and then the
dice, once for everybody.
"""

from collections.abc import Sequence
from typing import Any

import pytest

from dndsim.actions.attack import Attack
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.monk.extra_attack import ExtraAttack
from dndsim.features.species.dragonborn.breath_weapon import BreathWeapon
from dndsim.rules.enums import Ability, ActionCost, DamageType, RecoveryTrigger
from golden_harness import ScriptedRngFactory
from interaction_fixtures import Resists
from monk_fixtures import ALLIES, HERO, begin, fight, one, take
from weapon_fixtures import LONGSWORD

ID = BreathWeapon.ID


def breathing(
    *features: Any,
    level: int = 5,
    dragon: str = "Red",
    foes: Sequence[Creature] = (),
    allies: Sequence[Creature] = (),
) -> tuple[World, Creature, Creature]:
    hero = one(
        "Hero",
        cell=Cell(0, 0),
        seat=HERO,
        scores={Ability.CONSTITUTION: 16},
        level=level,
        weapon=LONGSWORD,
        player_character=True,
    )
    hero.attach(BreathWeapon(hero, lineage=dragon))
    return fight(*features, hero=hero, foes=foes, allies=allies)


def uses(hero: Creature) -> int:
    return hero.resources[ID].current


@pytest.mark.parametrize(("d20", "left"), [(13, 47), (14, 54)])
def test_two_dice_or_half(d20: int, left: int) -> None:
    world, hero, foe = breathing()
    assert take(world, hero, ID, [d20, 4, 9])
    # 4 + 9 = 13, or 13 // 2 = 6.
    assert foe.hp == left
    # 3 - 1.
    assert (hero.hp, uses(hero)) == (60, 2)
    assert not hero.economy.can_spend(ActionCost.ACTION)


@pytest.mark.parametrize(
    ("level", "faces", "left"),
    [(4, [3], 57), (10, [3, 4], 53), (11, [3, 4, 5], 48), (17, [3, 4, 5, 6], 42)],
)
def test_the_dice_of_each_level(level: int, faces: list[int], left: int) -> None:
    world, hero, foe = breathing(level=level)
    take(world, hero, ID, [1, *faces])
    # 60 - 3, - 4 more from level 5, - 5 from 11 and - 6 from 17.
    assert foe.hp == left


@pytest.mark.parametrize(
    ("dragon", "resisted", "left"),
    [
        ("Red", DamageType.FIRE, 54),
        ("White", DamageType.COLD, 54),
        ("White", DamageType.FIRE, 47),
    ],
)
def test_the_dragon_s_type(dragon: str, resisted: DamageType, left: int) -> None:
    world, hero, foe = breathing(dragon=dragon)
    foe.attach(Resists(foe, resisted))
    take(world, hero, ID, [1, 4, 9])
    # 60 - 13 // 2, or 60 - 13.
    assert foe.hp == left


def test_the_cone_catches_everybody_in_it() -> None:
    ally = one("Ally", cell=Cell(2, 1), seat=ALLIES)
    wide, far = one("Wide", cell=Cell(3, -1)), one("Far", cell=Cell(4, 0))
    world, hero, foe = breathing(foes=[one("Foe"), wide, far], allies=[ally])
    take(world, hero, ID, [1, 20, 1, 4, 9], shape="cone")
    # 60 - 13, and 60 - 6 for the second save; the last stands 20 feet off.
    assert (ally.hp, foe.hp, wide.hp, far.hp) == (47, 54, 47, 60)


def test_the_line_is_30_feet_long_and_5_wide() -> None:
    wide, far = one("Wide", cell=Cell(3, 1)), one("Far", cell=Cell(6, 0))
    out = one("Out", cell=Cell(7, 0))
    world, hero, foe = breathing(foes=[one("Foe"), wide, far, out])
    take(world, hero, ID, [1, 1, 4, 9], shape="line")
    # 60 - 13 for the two on it, the second at 30 feet; the other is at 35.
    assert (foe.hp, wide.hp, far.hp, out.hp) == (47, 60, 47, 60)


def test_toward_the_creature_chosen() -> None:
    west = one("West", cell=Cell(-3, 0))
    world, hero, foe = breathing(foes=[one("Foe"), west])
    take(world, hero, ID, [1, 4, 9], at="farthest of enemies")
    # 60 - 13.
    assert (foe.hp, west.hp) == (60, 47)


def test_the_line_for_one_that_no_cone_reaches() -> None:
    world, hero, foe = breathing(foes=[one("Foe", cell=Cell(4, 0))])
    take(world, hero, ID, [1, 4, 9], shape="cone")
    # 60 - 13, at 20 feet.
    assert foe.hp == 47


def test_not_with_nobody_in_either_area() -> None:
    world, hero, _ = breathing(foes=[one("Foe", cell=Cell(7, 0))])
    assert not take(world, hero, ID)


def test_it_replaces_one_attack_of_the_action(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = breathing(ExtraAttack)
    take(world, hero, ID, [1, 4, 9])
    # One of the two, and not the other.
    assert not take(world, hero, ID)
    Attack(hero, foe, world=world).execute(rng=scripted_rng([12, 4]))
    # 60 - 13, and 12 + 3 hits AC 15 with a Longsword for 4 + 0.
    assert foe.hp == 43
    assert not Attack(hero, foe, world=world).is_legal()


def test_as_often_as_the_proficiency_bonus_until_a_long_rest() -> None:
    world, hero, foe = breathing()
    for round_number in (1, 2, 3):
        begin(world, hero, round_number)
        assert take(world, hero, ID, [1, 1, 1])
    begin(world, hero, 4)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not take(world, hero, ID)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    # 60 - 2 - 2 - 2, and a bonus of +3.
    assert (foe.hp, uses(hero)) == (54, 3)
