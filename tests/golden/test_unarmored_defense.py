"""Unarmored Defense (XPHB 51): "While you aren't wearing any armor, your base
Armor Class equals 10 plus your Dexterity and Constitution modifiers. You can use a
Shield and still gain this benefit."

The Barbarian has Dexterity 14 (+2) and Constitution 16 (+3).
"""

from types import MappingProxyType

import pytest

from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour, StatBlock
from dndsim.features.classes.barbarian.unarmored_defense import UnarmoredDefense
from dndsim.rules.enums import Ability, Outcome
from golden_harness import Strike
from interaction_fixtures import fighter
from weapon_fixtures import BREASTPLATE, LEATHER_ARMOR, PLATE_ARMOR


def barbarian(armour: Armour = UNARMOURED, *, shield: bool = False) -> Creature:
    scores = dict.fromkeys(Ability, 10) | {
        Ability.DEXTERITY: 14,
        Ability.CONSTITUTION: 16,
    }
    creature = Creature(
        name="Barbarian",
        stats=StatBlock(abilities=MappingProxyType(scores), max_hp=40),
        position=Cell(1, 0),
        armour=armour,
        shield=shield,
    )
    creature.attach(UnarmoredDefense(creature))
    return creature


def test_constitution_is_added_and_a_shield_is_too() -> None:
    # 10 + 2 + 3 = 15, and a Shield's +2 is 17.
    assert barbarian().armour_class == 15
    assert barbarian(shield=True).armour_class == 17


@pytest.mark.parametrize(
    ("armour", "armour_class"),
    [
        (LEATHER_ARMOR, 13),  # 11 + 2
        (BREASTPLATE, 16),  # 14 + 2
        (PLATE_ARMOR, 18),
        (Armour.natural(13), 13),
    ],
)
def test_armour_worn_is_left_alone(armour: Armour, armour_class: int) -> None:
    # The table's number and what of Dexterity it takes; no Constitution.
    assert barbarian(armour).armour_class == armour_class


def test_an_attack_is_rolled_against_it(strike: Strike) -> None:
    # The Fighter's +7: 7 + 7 = 14 misses AC 15, and 8 + 7 = 15 hits.
    assert strike(fighter(), barbarian(), [7]).outcome is Outcome.MISS
    assert strike(fighter(), barbarian(), [8, 1, 1]).outcome is Outcome.HIT
