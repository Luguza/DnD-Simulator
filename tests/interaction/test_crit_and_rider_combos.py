"""Critical hits meeting riders, flat bonuses, Advantage and defences.

The attacker is level 5 with Strength 16: +3, proficiency +3, a greatsword for
2d6 + 3 slashing, so an attack rolls d20 + 6. The target has AC 15 and 60 hit
points. A critical hit doubles a part's dice and never its flat (DESIGN.md
§ Structural prevention); the dice roll in the order their parts joined the bag.
"""

from typing import Final

from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.rules.enums import DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import (
    AcBonus,
    Advantage,
    AttackBonus,
    DamageBonus,
    Disadvantage,
    MissDamage,
    Resist,
    Rider,
    Vulnerable,
    creature,
    dodger,
    dummy,
    rage,
    sneak,
)
from weapon_fixtures import RAPIER

WEAPON: Final = "engine.attack"
RIDER: Final = Rider.ID
BONUS: Final = DamageBonus.ID
RAGING: Final = Raging.ID
SNEAK: Final = SneakAttack.ID


def test_a_crit_doubles_the_weapon_dice_and_not_the_modifier(strike: Strike) -> None:
    # 4d6 of 1s = 4, + 3 once.
    struck = strike(creature(), dummy(), [20, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 7}
    assert struck.damage_dealt == 7


def test_a_crit_doubles_a_riders_dice(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(Rider(attacker))
    # Weapon 4d6 of 2s + 3 = 11, then the rider's 2d6 of 3s = 6.
    struck = strike(attacker, dummy(), [20, 2, 2, 2, 2, 3, 3])
    assert struck.parts_by_source == {WEAPON: 11, RIDER: 6}
    assert struck.damage_dealt == 17


def test_a_crit_does_not_double_a_flat_bonus(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(DamageBonus(attacker))
    struck = strike(attacker, dummy(), [20, 1, 1, 1, 1])
    assert struck.parts_by_source == {WEAPON: 7, BONUS: 3}
    assert struck.damage_dealt == 10


def test_a_rider_and_a_flat_bonus_on_an_ordinary_hit(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(Rider(attacker))
    attacker.attach(DamageBonus(attacker))
    # 10 + 6 = 16 hits; 2 + 3 + 3 = 8; rider 1d6 = 4; bonus 3.
    struck = strike(attacker, dummy(), [10, 2, 3, 4])
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 8, RIDER: 4, BONUS: 3}
    assert struck.damage_dealt == 15


def test_a_natural_20_hits_any_ac_and_still_doubles_the_rider(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(Rider(attacker))
    struck = strike(attacker, dummy(ac=30), [20, 1, 1, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 7, RIDER: 2}


def test_a_19_crit_range_that_misses_the_ac_adds_no_rider(strike: Strike) -> None:
    attacker = creature()
    attacker.crit_threshold = 19
    attacker.attach(Rider(attacker))
    # 19 + 6 = 25 misses AC 30: a crit below 20 still has to hit.
    struck = strike(attacker, dummy(ac=30), [19])
    assert struck == (Outcome.MISS, 0, {})


def test_a_19_crit_range_that_hits_doubles_the_rider(strike: Strike) -> None:
    attacker = creature()
    attacker.crit_threshold = 19
    attacker.attach(Rider(attacker))
    struck = strike(attacker, dummy(), [19, 1, 1, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 7, RIDER: 2}
    assert struck.damage_dealt == 9


def test_a_natural_1_deals_only_miss_damage_undoubled(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(Rider(attacker))
    attacker.attach(DamageBonus(attacker))
    attacker.attach(MissDamage(attacker))
    # 1 + 6 = 7 would beat AC 5, but a natural 1 misses. The miss's 1d6 is not
    # doubled, and neither the hit's rider nor `on_damage_roll`'s bonus is added.
    struck = strike(attacker, dummy(ac=5), [1, 4])
    assert struck.outcome is Outcome.CRITICAL_MISS
    assert struck.parts_by_source == {MissDamage.ID: 4}
    assert struck.damage_dealt == 4


def test_advantage_takes_the_20(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(Advantage(attacker))
    struck = strike(attacker, dummy(), [3, 20, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 7


def test_disadvantage_drops_the_20(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(Disadvantage(attacker))
    # min(20, 3) + 6 = 9 misses.
    struck = strike(attacker, dummy(), [20, 3])
    assert struck == (Outcome.MISS, 0, {})


def test_advantage_and_disadvantage_roll_one_die_which_can_crit(
    strike: Strike,
) -> None:
    attacker = creature()
    attacker.attach(Advantage(attacker))
    attacker.attach(Disadvantage(attacker))
    struck = strike(attacker, dummy(), [20, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 7


def test_an_attack_bonus_die_is_drawn_before_the_d20(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(AttackBonus(attacker))
    target = dummy()
    target.attach(AcBonus(target))
    # 1d4 = 4 first, then 10: 10 + 6 + 4 = 20 meets AC 15 + 5; 3 + 4 + 3 = 10.
    struck = strike(attacker, target, [4, 10, 3, 4])
    assert struck.outcome is Outcome.HIT
    assert struck.damage_dealt == 10


def test_an_ac_bonus_does_not_stop_a_natural_20(strike: Strike) -> None:
    attacker = creature()
    attacker.attach(AttackBonus(attacker))
    target = dummy()
    target.attach(AcBonus(target))
    struck = strike(attacker, target, [1, 20, 1, 1, 1, 1])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 7


def test_a_crit_is_resisted_after_it_is_doubled(strike: Strike) -> None:
    target = dummy()
    target.attach(Resist(target, DamageType.SLASHING))
    # 4d6 of 6s + 3 = 27, halved: 13.
    struck = strike(creature(), target, [20, 6, 6, 6, 6])
    assert struck.damage_dealt == 13


def test_a_crits_rider_is_resisted_by_its_own_type(strike: Strike) -> None:
    attacker, target = creature(), dummy()
    attacker.attach(Rider(attacker))
    target.attach(Resist(target, DamageType.FIRE))
    # Slashing 11 whole; fire 6 halved to 3.
    struck = strike(attacker, target, [20, 2, 2, 2, 2, 3, 3])
    assert struck.total_damage == 17
    assert struck.damage_dealt == 14


def test_a_crits_two_types_one_resisted_one_vulnerable(strike: Strike) -> None:
    attacker, target = creature(), dummy()
    attacker.attach(Rider(attacker))
    target.attach(Resist(target, DamageType.SLASHING))
    target.attach(Vulnerable(target, DamageType.FIRE))
    # Slashing 11 halved to 5; fire 6 doubled to 12.
    struck = strike(attacker, target, [20, 2, 2, 2, 2, 3, 3])
    assert struck.damage_dealt == 17


def test_a_raging_crit_with_a_rider_and_a_bonus(strike: Strike) -> None:
    attacker = creature()
    rage(attacker)
    attacker.attach(Rider(attacker))
    attacker.attach(DamageBonus(attacker))
    # Weapon 4 + 3 = 7; rider 2d6 of 1s = 2; bonus 3; Rage Damage 2, none doubled.
    struck = strike(attacker, dummy(), [20, 1, 1, 1, 1, 1, 1])
    assert struck.parts_by_source == {WEAPON: 7, RIDER: 2, BONUS: 3, RAGING: 2}
    assert struck.damage_dealt == 14


def test_a_strength_rapier_crit_takes_rage_and_sneak_attack(strike: Strike) -> None:
    attacker = sneak(creature(weapon=RAPIER))
    rage(attacker)
    attacker.attach(Advantage(attacker))
    # Finesse takes Strength +3 over Dexterity +0, so Rage Damage applies.
    # Rapier 2d8 of 1s + 3 = 5; Sneak Attack 6d6 of 1s = 6; Rage Damage 2.
    struck = strike(attacker, dummy(), [20, 3, 1, 1] + [1] * 6)
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 5, SNEAK: 6, RAGING: 2}
    assert struck.damage_dealt == 13


def test_a_dexterity_rapier_takes_sneak_attack_and_no_rage(strike: Strike) -> None:
    attacker = sneak(creature(weapon=RAPIER, dexterity=18))
    rage(attacker)
    attacker.attach(Advantage(attacker))
    # Dexterity +4 over Strength +3: 12 + 4 + 3 = 19 hits; 5 + 4 = 9; 3d6 = 3.
    struck = strike(attacker, dummy(), [12, 12, 5, 1, 1, 1])
    assert struck.parts_by_source == {WEAPON: 9, SNEAK: 3}
    assert struck.damage_dealt == 12


def test_a_raging_crit_is_dodged_whole(strike: Strike) -> None:
    attacker, target = creature(), dodger(dummy())
    rage(attacker)
    # 4d6 of 2s + 3 = 11, Rage Damage 2: 13, halved: 6.
    struck = strike(attacker, target, [20, 2, 2, 2, 2])
    assert struck.total_damage == 13
    assert struck.damage_dealt == 6
