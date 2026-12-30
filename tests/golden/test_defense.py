"""Defense (XPHB 209): "While you're wearing Light, Medium, or Heavy armor, you
gain a +1 bonus to Armor Class."

The owner has Dexterity 16 (+3). The foe has Strength 16 and a longsword: +6, for
1d8 + 3.
"""

import pytest
from mastery_fixtures import HERO, fighter

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour
from dndsim.features.feats.defense import Defense
from dndsim.rules.enums import Ability, Outcome
from golden_harness import Strike
from weapon_fixtures import BREASTPLATE, CHAIN_MAIL, LEATHER_ARMOR, LONGSWORD


def defender(armour: Armour, *, shield: bool = False) -> Creature:
    hero = fighter("Hero", seat=HERO, dexterity=16)
    hero.armour = armour
    hero.shield = shield
    hero.attach(Defense(hero))
    return hero


@pytest.mark.parametrize(
    ("armour", "shield", "armour_class"),
    [
        (LEATHER_ARMOR, False, 15),  # Light: 11 + 3, + 1
        (BREASTPLATE, False, 17),  # Medium: 14 + 2 at most, + 1
        (CHAIN_MAIL, False, 17),  # Heavy: 16, + 1
        (CHAIN_MAIL, True, 19),  # 16 + 2 for the Shield, + 1
        (UNARMOURED, False, 13),  # none: 10 + 3
        (UNARMOURED, True, 15),  # a Shield is not worn armour: 10 + 3 + 2
        # Nor is an Unarmored Defense: 10 + 3, + 0 for Constitution 10.
        (Armour.unarmoured(Ability.CONSTITUTION), False, 13),
    ],
)
def test_worn_armour_and_nothing_else_is_one_better(
    armour: Armour, shield: bool, armour_class: int
) -> None:
    assert defender(armour, shield=shield).armour_class == armour_class


def test_a_hit_on_the_number_becomes_a_miss(strike: Strike) -> None:
    hero = defender(CHAIN_MAIL)
    foe = fighter("Foe", LONGSWORD, cell=1, strength=16)
    # AC 17: 10 + 6 = 16 would hit Chain Mail and misses; 11 + 6 = 17 hits, for
    # 5 + 3 = 8.
    assert strike(foe, hero, [10]).outcome is Outcome.MISS
    assert strike(foe, hero, [11, 5]).damage_dealt == 8
