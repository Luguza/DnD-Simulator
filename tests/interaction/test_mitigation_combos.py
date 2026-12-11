"""Resistance, vulnerability and immunity meeting reductions, halvings and
temporary hit points on a hit.

The attacker is level 5 with Strength 16, a greatsword for 2d6 + 3 slashing at
d20 + 6. The order is `engine/damage.py`'s: immunity, reductions, halvings,
resistance, vulnerability, temporary hit points (XPHB "Damage and Healing";
`docs/decisions.md` § w1e). Resistance and Vulnerability each count once.
"""

from dndsim.conditions.petrified import Petrified
from dndsim.creatures.creature import Creature
from dndsim.rules.enums import DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import (
    Advantage,
    Halve,
    Immune,
    Reduce,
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

SLASHING = DamageType.SLASHING
HIT_FOR_11 = [10, 3, 5]
"""10 + 6 = 16 hits AC 15 or less; 3 + 5 + 3 = 11 slashing."""


def raging_dodger() -> Creature:
    """A level 5 Barbarian-Rogue, raging, with Uncanny Dodge, AC 10."""
    target = dodger(creature("Raging Rogue", cells=1))
    rage(target)
    return target


def test_rage_dodge_and_vulnerability(strike: Strike) -> None:
    target = raging_dodger()
    target.attach(Vulnerable(target, SLASHING))
    # 11 halved by the dodge: 5; resisted: 2; vulnerable: 4.
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 4


def test_rage_dodge_and_a_reduction(strike: Strike) -> None:
    target = raging_dodger()
    target.attach(Reduce(target))
    # 11 - 3 = 8; halved: 4; resisted: 2.
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 2


def test_rage_dodge_and_a_reduction_on_a_crit(strike: Strike) -> None:
    target = raging_dodger()
    target.attach(Reduce(target))
    # 4d6 of 3s + 3 = 15; - 3 = 12; halved: 6; resisted: 3. Resisting before
    # the reduction would give 15 // 2 - 3 = 4, halved: 2.
    struck = strike(creature(), target, [20, 3, 3, 3, 3])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 3


def test_two_halvings_halve_twice(strike: Strike) -> None:
    target = dodger(dummy())
    target.attach(Halve(target))
    # 11 -> 5 -> 2: a halving is not Resistance, which counts once.
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 2


def test_two_resistances_count_once(strike: Strike) -> None:
    target = dummy()
    target.attach(Resist(target, SLASHING))
    target.attach(Resist(target, SLASHING))
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 5


def test_petrified_and_a_resistance_count_once(strike: Strike) -> None:
    target = dummy()
    target.attach(Resist(target, SLASHING))
    target.effects.apply(Petrified(target))
    # Petrified grants Advantage: max(10, 10). 11 resisted once: 5.
    assert strike(creature(), target, [10, 10, 3, 5]).damage_dealt == 5


def test_two_vulnerabilities_count_once(strike: Strike) -> None:
    target = dummy()
    target.attach(Vulnerable(target, SLASHING))
    target.attach(Vulnerable(target, SLASHING))
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 22


def test_resistance_and_vulnerability_on_odd_damage(strike: Strike) -> None:
    target = dummy()
    target.attach(Resist(target, SLASHING))
    target.attach(Vulnerable(target, SLASHING))
    # 11 // 2 = 5, doubled: 10, not 11.
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 10


def test_immunity_beats_vulnerability_and_a_reduction(strike: Strike) -> None:
    target = dummy()
    target.attach(Immune(target, SLASHING))
    target.attach(Vulnerable(target, SLASHING))
    target.attach(Reduce(target))
    struck = strike(creature(), target, HIT_FOR_11)
    assert struck.damage_dealt == 0
    assert target.hp == 60


def test_immunity_leads_the_reduction_on_a_mixed_hit(strike: Strike) -> None:
    attacker, target = creature(), dummy()
    attacker.attach(Rider(attacker))
    target.attach(Immune(target, SLASHING))
    target.attach(Reduce(target))
    # Slashing 11 is gone before the reduction, which takes 3 of the fire 6.
    struck = strike(attacker, target, [10, 3, 5, 6])
    assert struck.total_damage == 17
    assert struck.damage_dealt == 3


def test_rage_resists_the_weapon_and_not_a_fire_rider(strike: Strike) -> None:
    attacker, target = creature(), creature("Barbarian", cells=1)
    attacker.attach(Rider(attacker))
    rage(target)
    # Slashing 2 + 3 + 3 = 8 resisted: 4; fire 4 whole.
    assert strike(attacker, target, [10, 2, 3, 4]).damage_dealt == 8


def test_a_reduction_is_spent_in_proportion_before_one_type_is_resisted(
    strike: Strike,
) -> None:
    attacker, target = creature(), dummy()
    attacker.attach(Rider(attacker))
    target.attach(Reduce(target))
    target.attach(Resist(target, DamageType.FIRE))
    # Slashing 3 + 3 + 3 = 9, fire 5: 14 - 3 = 11, spread 9 : 5 by Jefferson's
    # method as 7 slashing and 4 fire; the fire resisted: 7 + 2 = 9.
    struck = strike(attacker, target, [10, 3, 3, 5])
    assert struck.total_damage == 14
    assert struck.damage_dealt == 9


def test_sneak_attack_reduced_then_resisted_with_the_weapon(strike: Strike) -> None:
    attacker = sneak(creature(strength=10, dexterity=16, weapon=RAPIER))
    attacker.attach(Advantage(attacker))
    target = dummy()
    target.attach(Reduce(target))
    target.attach(Resist(target, DamageType.PIERCING))
    # 12 + 3 + 3 = 18 hits; rapier 5 + 3 = 8 and 3d6 = 15, all piercing:
    # 23 - 3 = 20, resisted: 10.
    struck = strike(attacker, target, [12, 12, 5, 4, 5, 6])
    assert struck.total_damage == 23
    assert struck.damage_dealt == 10


def test_a_reduction_past_zero_is_not_halved_below_it(strike: Strike) -> None:
    target = dummy()
    target.attach(Reduce(target))
    target.attach(Halve(target))
    # Strength 10: 15 + 0 + 3 = 18 hits for 1 + 1 = 2; 2 - 3 floors at 0.
    struck = strike(creature(strength=10), target, [15, 1, 1])
    assert struck.outcome is Outcome.HIT
    assert struck.damage_dealt == 0
    assert target.hp == 60


def test_temporary_hit_points_take_what_resistance_leaves(strike: Strike) -> None:
    target = dummy()
    target.attach(Resist(target, SLASHING))
    target.temp_hp = 5
    # 11 resisted: 5, all of it absorbed.
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 5
    assert (target.temp_hp, target.hp) == (0, 60)


def test_temporary_hit_points_run_out_into_hit_points(strike: Strike) -> None:
    target = dummy()
    target.attach(Resist(target, SLASHING))
    target.temp_hp = 3
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 5
    assert (target.temp_hp, target.hp) == (0, 58)


def test_temporary_hit_points_after_rage_and_dodge(strike: Strike) -> None:
    target = raging_dodger()
    target.temp_hp = 3
    # 11 halved: 5; resisted: 2; from the 3 temporary hit points.
    assert strike(creature(), target, HIT_FOR_11).damage_dealt == 2
    assert (target.temp_hp, target.hp) == (1, 60)
