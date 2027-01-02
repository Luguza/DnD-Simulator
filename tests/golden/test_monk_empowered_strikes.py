"""Empowered Strikes (XPHB 103): "Whenever you deal damage with your Unarmed Strike, it
can deal your choice of Force damage or its normal damage type."

The Monk of `monk_fixtures.py` has Strength 10 and its Martial Arts die, a d8: an
Unarmed Strike is at +3 and a 12 hits AC 15, for 1d8 Bludgeoning.
"""

import pytest

from dndsim.apl.apl import Entry
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.classes.monk.empowered_strikes import EmpoweredStrikes
from dndsim.features.classes.monk.martial_arts_die import MartialArtsDie
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import Flaming, Resists
from monk_fixtures import fight, monk
from weapon_fixtures import SHORTSWORD


@pytest.mark.parametrize("first", [True, False])
def test_an_unarmed_strike_deals_force(strike: Strike, first: bool) -> None:
    order = [EmpoweredStrikes, MartialArtsDie]
    _, hero, foe = fight(*(order if first else reversed(order)))
    foe.attach(Resists(foe, DamageType.BLUDGEONING))
    # All 8, and a Critical Hit's 8 + 5 = 13.
    assert strike(hero, foe, [12, 8], weapon=UNARMED_STRIKE).damage_dealt == 8
    assert strike(hero, foe, [20, 8, 5], weapon=UNARMED_STRIKE).damage_dealt == 13


@pytest.mark.parametrize(
    ("entries", "dealt"),
    [
        (None, 4),  # Force: 8 // 2
        ([], 8),
    ],
)
def test_the_choice_is_the_policy_s(
    strike: Strike, entries: list[Entry] | None, dealt: int
) -> None:
    _, hero, foe = fight(EmpoweredStrikes, MartialArtsDie, entries=entries)
    foe.attach(Resists(foe, DamageType.FORCE))
    assert strike(hero, foe, [12, 8], weapon=UNARMED_STRIKE).damage_dealt == dealt


def test_not_what_has_a_type_of_its_own(strike: Strike) -> None:
    _, hero, foe = fight(EmpoweredStrikes)
    hero.attach(Flaming(hero))
    foe.attach(Resists(foe, DamageType.FIRE))
    # 1 Force and 6 // 2 Fire.
    assert strike(hero, foe, [12, 6], weapon=UNARMED_STRIKE).damage_dealt == 4


def test_not_a_weapon(strike: Strike) -> None:
    _, hero, foe = fight(EmpoweredStrikes, hero=monk(weapon=SHORTSWORD))
    foe.attach(Resists(foe, DamageType.PIERCING))
    # (4 + 3) // 2.
    assert strike(hero, foe, [9, 4]).damage_dealt == 3
