"""Unarmored Defense, the Monk's (XPHB 101): "While you aren't wearing armor or wielding
a Shield, your base Armor Class equals 10 plus your Dexterity and Wisdom modifiers."

The Monk has Dexterity 16, +3, and Wisdom 18, +4.
"""

import pytest

from dndsim.creatures.stats import UNARMOURED, Armour
from dndsim.features.classes.monk.unarmored_defense import UnarmoredDefense
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from monk_fixtures import fight, monk
from weapon_fixtures import BREASTPLATE, LEATHER_ARMOR, LONGSWORD


def test_wisdom_is_added() -> None:
    _, hero, _ = fight(UnarmoredDefense, hero=monk(wisdom=18))
    # 10 + 3 + 4 = 17.
    assert hero.armour_class == 17


def test_not_with_a_shield() -> None:
    _, hero, _ = fight(UnarmoredDefense, hero=monk(wisdom=18, shield=True))
    # 10 + 3, and the Shield's 2.
    assert hero.armour_class == 15


@pytest.mark.parametrize(
    ("armour", "armour_class"),
    [
        (LEATHER_ARMOR, 14),  # 11 + 3
        (BREASTPLATE, 16),  # 14 + 2
        (Armour.natural(13), 13),
    ],
)
def test_not_in_armor(armour: Armour, armour_class: int) -> None:
    _, hero, _ = fight(UnarmoredDefense, hero=monk(wisdom=18, armour=armour))
    # The table's number and what of Dexterity it takes; no Wisdom.
    assert hero.armour_class == armour_class


def test_armor_put_on_later_takes_its_place() -> None:
    _, hero, _ = fight(UnarmoredDefense, hero=monk(wisdom=18, armour=UNARMOURED))
    hero.armour = LEATHER_ARMOR
    # 11 + 3 = 14.
    assert hero.armour_class == 14


def test_an_attack_is_rolled_against_it(strike: Strike) -> None:
    _, hero, foe = fight(UnarmoredDefense, hero=monk(wisdom=18))
    # The foe's +3: 13 + 3 = 16 misses AC 17, and 14 + 3 = 17 hits.
    assert strike(foe, hero, [13], weapon=LONGSWORD).outcome is Outcome.MISS
    assert strike(foe, hero, [14, 1], weapon=LONGSWORD).outcome is Outcome.HIT
