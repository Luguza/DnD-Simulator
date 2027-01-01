"""Martial Arts (XPHB 101): "Your practice of martial arts gives you mastery of combat
styles that use your Unarmed Strike and Monk weapons, which are the following: Simple
Melee Weapons. Martial Melee Weapons that have the Light property. You gain the
following benefits while you are unarmed or wielding only Monk weapons and you aren't
wearing armor or wielding a Shield. Bonus Unarmed Strike. Martial Arts Die. Dexterous
Attacks."

The Monk of `monk_fixtures.py`, with all three benefits: an Unarmed Strike at +6 for
1d8 + 3. Without them it is at +3, for 1.
"""

from typing import Any

import pytest

from dndsim.creatures.stats import UNARMED_STRIKE, Armour
from dndsim.features.classes.monk.bonus_unarmed_strike import BonusUnarmedStrike
from dndsim.features.classes.monk.dexterous_attacks import DexterousAttacks
from dndsim.features.classes.monk.martial_arts import MartialArts
from dndsim.features.classes.monk.martial_arts_die import MartialArtsDie
from dndsim.features.classes.monk.monk_weapons import is_monk_weapon
from dndsim.features.classes.monk.unarmored_defense import UnarmoredDefense
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from monk_fixtures import fight, monk, take
from weapon_fixtures import (
    DAGGER,
    DART,
    GREATCLUB,
    HANDAXE,
    LEATHER_ARMOR,
    LONGBOW,
    LONGSWORD,
    QUARTERSTAFF,
    SHORTSWORD,
)

BENEFITS = (MartialArts, BonusUnarmedStrike, MartialArtsDie, DexterousAttacks)


@pytest.mark.parametrize(
    "kit",
    [
        {},
        {"weapon": SHORTSWORD},
        {"weapon": QUARTERSTAFF},
        {"weapon": SHORTSWORD, "off_hand": DAGGER},
    ],
)
def test_unarmed_or_with_monk_weapons_it_has_all_three(
    strike: Strike, kit: dict[str, Any]
) -> None:
    world, hero, foe = fight(*BENEFITS, hero=monk(**kit))
    # 9 + 3 + 3 = 15 hits, for 5 + 3 = 8.
    assert strike(hero, foe, [9, 5], weapon=UNARMED_STRIKE).damage_dealt == 8
    # And as a Bonus Action, for 1 + 3 = 4: 60 - 8 - 4.
    assert take(world, hero, BonusUnarmedStrike.ID, [9, 1])
    assert foe.hp == 48


@pytest.mark.parametrize(
    "kit",
    [
        {"weapon": LONGSWORD},
        {"weapon": LONGBOW},
        {"weapon": SHORTSWORD, "off_hand": LONGSWORD},
        {"shield": True},
        {"armour": LEATHER_ARMOR},
        {"armour": Armour.natural(13)},
    ],
)
def test_otherwise_it_has_none(strike: Strike, kit: dict[str, Any]) -> None:
    world, hero, foe = fight(*BENEFITS, hero=monk(**kit))
    # Strength: 11 + 0 + 3 = 14 misses, and 12 hits for 1 + 0.
    assert strike(hero, foe, [11], weapon=UNARMED_STRIKE).outcome is Outcome.MISS
    assert strike(hero, foe, [12], weapon=UNARMED_STRIKE).damage_dealt == 1
    assert not take(world, hero, BonusUnarmedStrike.ID)


def test_unarmored_defense_is_no_armor(strike: Strike) -> None:
    _, hero, foe = fight(UnarmoredDefense, *BENEFITS)
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5], weapon=UNARMED_STRIKE).damage_dealt == 8


def test_what_is_a_monk_weapon() -> None:
    simple_melee = [DAGGER, HANDAXE, QUARTERSTAFF, GREATCLUB]
    assert all(map(is_monk_weapon, [*simple_melee, SHORTSWORD]))
    # Martial and not Light, Martial Ranged, Simple Ranged, and no weapon.
    assert not any(map(is_monk_weapon, [LONGSWORD, LONGBOW, DART, UNARMED_STRIKE]))
