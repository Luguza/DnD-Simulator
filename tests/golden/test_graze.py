"""Graze (XPHB 214): "If your attack roll with this weapon misses a creature, you
can deal damage to that creature equal to the ability modifier you used to make the
attack roll."

The hero has Strength 16 (+3) and proficiency +3: a greatsword at +6 for 2d6 + 3
Slashing against AC 15, so an 8 (14) misses and a 9 (15) hits.
"""

import pytest
from mastery_fixtures import HERO, fighter

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.features.mastery.graze import Graze
from dndsim.rules.enums import DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import WEAPON, Immune, Resists, Searing
from weapon_fixtures import GREATSWORD, MAUL


def pair(
    weapon: Weapon = GREATSWORD, strength: int = 16, *, masters: bool = True
) -> tuple[Creature, Creature]:
    hero = fighter("Hero", weapon, seat=HERO, strength=strength, masters=masters)
    hero.attach(Graze(hero))
    return hero, fighter("Foe", cell=1)


@pytest.mark.parametrize("d20", [1, 8])
def test_a_miss_deals_the_ability_modifier(strike: Strike, d20: int) -> None:
    struck = strike(*pair(), [d20])
    # Strength's +3, and no dice.
    assert struck.outcome is not Outcome.HIT
    assert struck.parts_by_source == {"mastery.graze": 3}
    assert struck.damage_dealt == 3


def test_a_hit_is_only_a_hit(strike: Strike) -> None:
    # 3 + 4 + 3 = 10.
    assert strike(*pair(), [9, 3, 4]).parts_by_source == {WEAPON: 10}


@pytest.mark.parametrize("strength", [10, 8])
def test_a_modifier_of_zero_or_less_deals_nothing(
    strike: Strike, strength: int
) -> None:
    # Too weak for a Heavy weapon: two d20s, the lower counts.
    assert strike(*pair(strength=strength), [2, 2]).damage_dealt == 0


def test_a_weapon_not_mastered_does_not_graze(strike: Strike) -> None:
    assert strike(*pair(masters=False), [8]).damage_dealt == 0


def test_a_weapon_with_another_mastery_does_not_graze(strike: Strike) -> None:
    assert strike(*pair(MAUL), [8]).damage_dealt == 0


def test_the_damage_is_the_weapon_s_type(strike: Strike) -> None:
    hero, foe = pair()
    foe.attach(Resists(foe, DamageType.SLASHING))
    # Half of 3, rounded down; then none of it.
    assert strike(hero, foe, [8]).damage_dealt == 1
    foe.attach(Immune(foe, DamageType.SLASHING))
    assert strike(hero, foe, [8]).damage_dealt == 0


def test_what_adds_to_a_damage_roll_does_not_increase_it(strike: Strike) -> None:
    hero, foe = pair()
    hero.attach(Searing(hero))
    # Strength's +3 alone.
    assert strike(hero, foe, [8]).damage_dealt == 3
