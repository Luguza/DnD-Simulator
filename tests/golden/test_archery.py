"""Archery (XPHB 209): "You gain a +2 bonus to attack rolls you make with Ranged
weapons."

The hero has Dexterity 16: +6 to hit without the feat and +8 with it, against
AC 15, for the weapon's die + 3. The foe is out of everybody's reach.
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.archery import Archery
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from weapon_fixtures import DAGGER, DART, LONGBOW


def fight(weapon: Weapon, *, apart: int = 2) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", weapon, seat=HERO, dexterity=16)
    foe = fighter("Foe", cell=apart)
    hero.attach(Archery(hero))
    return seated([hero], [foe]), hero, foe


@pytest.mark.parametrize("weapon", [LONGBOW, DART])
def test_a_ranged_weapon_hits_two_lower(strike: Strike, weapon: Weapon) -> None:
    world, hero, foe = fight(weapon)
    # 7 + 6 + 2 = 15 hits, for 4 + 3 = 7: the bonus is to the attack roll alone.
    assert strike(hero, foe, [7, 4], world=world).damage_dealt == 7
    # 6 + 6 + 2 = 14 misses.
    assert strike(hero, foe, [6], world=world).outcome is Outcome.MISS


@pytest.mark.parametrize("apart", [1, 2])
def test_a_melee_weapon_has_no_bonus_swung_or_thrown(
    strike: Strike, apart: int
) -> None:
    world, hero, foe = fight(DAGGER, apart=apart)
    # 8 + 6 = 14 misses; 9 + 6 = 15 hits.
    assert strike(hero, foe, [8], world=world).outcome is Outcome.MISS
    assert strike(hero, foe, [9, 1], world=world).outcome is Outcome.HIT


def test_the_profile() -> None:
    _, hero, _ = fight(LONGBOW)
    # The quote's +2.
    assert Archery.BUFF_PROFILE.of(Archery(hero)) == Perturbation(to_hit=2)
