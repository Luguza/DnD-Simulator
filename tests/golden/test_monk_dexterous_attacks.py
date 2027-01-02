"""Dexterous Attacks (XPHB 101): "You can use your Dexterity modifier instead of your
Strength modifier for the attack and damage rolls of your Unarmed Strikes and Monk
weapons. In addition, when you use the Grapple or Shove option of your Unarmed Strike,
you can use your Dexterity modifier instead of your Strength modifier to determine the
save DC."

The Monk of `monk_fixtures.py`: Dexterity +3, Strength +0, proficiency +3.
"""

import pytest

from dndsim.actions.unarmed import unarmed_dc
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.monk.dexterous_attacks import DexterousAttacks
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from monk_fixtures import fight, monk
from weapon_fixtures import LONGSWORD, QUARTERSTAFF


def test_an_unarmed_strike_by_dexterity(strike: Strike) -> None:
    _, hero, foe = fight(DexterousAttacks)
    # 8 + 3 + 3 = 14 misses, and 9 hits for 1 + 3 = 4.
    assert strike(hero, foe, [8], weapon=UNARMED_STRIKE).outcome is Outcome.MISS
    assert strike(hero, foe, [9], weapon=UNARMED_STRIKE).damage_dealt == 4


def test_a_monk_weapon_by_dexterity(strike: Strike) -> None:
    _, hero, foe = fight(DexterousAttacks, hero=monk(weapon=QUARTERSTAFF))
    # 9 + 3 + 3 = 15 hits for 6 + 3 = 9, and a Critical Hit for 6 + 5 + 3 = 14.
    assert strike(hero, foe, [9, 6]).damage_dealt == 9
    assert strike(hero, foe, [20, 6, 5]).damage_dealt == 14


def test_another_weapon_by_strength(strike: Strike) -> None:
    _, hero, foe = fight(DexterousAttacks, hero=monk(weapon=LONGSWORD))
    # 11 + 0 + 3 = 14 misses, and 12 hits for 8 + 0.
    assert strike(hero, foe, [11]).outcome is Outcome.MISS
    assert strike(hero, foe, [12, 8]).damage_dealt == 8


@pytest.mark.parametrize(
    ("strength", "dc"),
    [
        (10, 14),  # 8 + 3 + Dexterity's 3
        (18, 15),  # 8 + 3 + Strength's 4, which is more
    ],
)
def test_the_dc_of_a_grapple_or_shove(strength: int, dc: int) -> None:
    _, hero, _ = fight(DexterousAttacks, hero=monk(strength=strength))
    assert unarmed_dc(hero) == dc


def test_the_dc_with_a_shield_in_hand() -> None:
    _, hero, _ = fight(DexterousAttacks, hero=monk(shield=True))
    # 8 + 3 + Strength's 0.
    assert unarmed_dc(hero) == 11
