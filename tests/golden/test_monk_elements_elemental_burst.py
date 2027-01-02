"""Elemental Burst (XPHB 106): "As a Magic action, you can expend 2 Focus Points to
cause elemental energy to burst in a 20-foot-radius Sphere centered on a point within
120 feet of yourself. Choose a damage type: Acid, Cold, Fire, Lightning, or Thunder.
Each creature in the Sphere must make a Dexterity saving throw. On a failed save, a
creature takes damage of the chosen type equal to three rolls of your Martial Arts die.
On a successful save, a creature takes half as much damage."

The Monk of `monk_fixtures.py` has five Focus Points, a d8 and a DC of 8 + 2 + 3 = 13,
which the d20 of anybody but the Monk, who adds 3, is held to alone. Everybody has 60
hit points. The saves are rolled in the order of seating, the Monk first, and then the
dice, once for everybody.
"""

import pytest

from dndsim.core.geometry import Cell
from dndsim.features.classes.monk.elements.elemental_burst import ElementalBurst
from dndsim.rules.enums import ActionCost, DamageType
from interaction_fixtures import Resists
from monk_fixtures import ALLIES, fight, one, points, take

ID = ElementalBurst.ID
FAR = Cell(10, 0)
"""50 feet from the Monk."""


@pytest.mark.parametrize(("d20", "left"), [(12, 47), (13, 54)])
def test_three_dice_or_half_for_two_points(d20: int, left: int) -> None:
    world, hero, foe = fight(ElementalBurst, foes=[one("Foe", cell=FAR)])
    assert take(world, hero, ID, [d20, 1, 4, 8])
    # 1 + 4 + 8 = 13, or 13 // 2 = 6.
    assert foe.hp == left
    # 5 - 2.
    assert (hero.hp, points(hero)) == (60, 3)
    assert not hero.economy.can_spend(ActionCost.ACTION)


def test_everybody_within_20_feet_on_one_roll() -> None:
    # 20 feet from the first foe, and 25.
    near, out = one("Near", cell=Cell(10, 4)), one("Out", cell=Cell(10, 5))
    ally = one("Ally", cell=Cell(6, 0), seat=ALLIES)
    foes = [one("Foe", cell=FAR), near, out]
    world, hero, foe = fight(ElementalBurst, foes=foes, allies=[ally])
    take(world, hero, ID, [1, 1, 20, 1, 4, 8], at="first of enemies")
    # 60 - 13 and, for the third save, 60 - 6.
    assert (ally.hp, foe.hp, near.hp, out.hp) == (47, 47, 54, 60)


def test_the_monk_too() -> None:
    world, hero, foe = fight(ElementalBurst)
    # 9 + 3 = 12 fails, and 10 + 3 would not.
    take(world, hero, ID, [9, 13, 1, 4, 8])
    # 60 - 13, and 60 - 6.
    assert (hero.hp, foe.hp) == (47, 54)


def test_of_the_type_chosen() -> None:
    world, hero, foe = fight(ElementalBurst, foes=[one("Foe", cell=FAR)])
    foe.attach(Resists(foe, DamageType.COLD))
    take(world, hero, ID, [1, 1, 4, 8], element="cold")
    # 60 - 13 // 2.
    assert foe.hp == 54


def test_from_120_feet_and_no_farther() -> None:
    world, hero, foe = fight(ElementalBurst, foes=[one("Foe", cell=Cell(25, 0))])
    # 125 feet.
    assert not take(world, hero, ID)
    other = one("Other", cell=Cell(24, 0))
    world.seat(other, "foes")
    take(world, hero, ID, [1, 1, 1, 4, 8])
    # Not on the farthest, which is caught all the same: 60 - 13.
    assert (foe.hp, other.hp) == (47, 47)


def test_not_for_one_point() -> None:
    world, hero, _ = fight(ElementalBurst, foes=[one("Foe", cell=FAR)])
    hero.resources.spend("monk.monks_focus", 4)
    assert not take(world, hero, ID)
