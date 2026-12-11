"""Resistance + halving: two or more defences against one instance of damage.

Rules: XPHB "Damage and Healing" (adjustments, then Resistance, then
Vulnerability); XPHB Rules Glossary, "Resistance", "Vulnerability",
"Immunity", "Temporary Hit Points", "Saving Throw"; the project's order is
`docs/decisions.md` § w1e.

The Fighter (Strength 18, proficiency +3) swings a greatsword at +7 for 2d6 + 4
Slashing; on `HIT` (10, then 3 and 4) it hits AC 15 for 3 + 4 + 4 = 11. The
Rager is a level 5 creature in a Rage with 60 hit points.
"""

from typing import Final

import pytest

from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.engine.saves import save_for_half, saving_throw
from dndsim.rules.enums import Ability, ActionCost, DamageType, SaveOutcome
from golden_harness import Strike
from interaction_fixtures import (
    Flaming,
    Halves,
    Immune,
    Policy,
    Reduces,
    Resists,
    Searing,
    Vulnerable,
    creature,
    dodge,
    dummy,
    fighter,
    rage,
)

HIT: Final = [10, 3, 4]
SLASHING: Final = DamageType.SLASHING
FIRE: Final = DamageType.FIRE
_STR_CON: Final = frozenset({Ability.STRENGTH, Ability.CONSTITUTION})


def rager(*, temp_hp: int = 0) -> Creature:
    target = creature("Rager", cell=1, strength=16, ac=None, saves=_STR_CON)
    rage(target)
    target.temp_hp = temp_hp
    return target


def dodger(target: Creature | None = None) -> Creature:
    target = target or dummy()
    dodge(target, Policy())
    return target


def test_uncanny_dodge_halves_before_vulnerability_doubles(strike: Strike) -> None:
    target = dodger()
    target.attach(Vulnerable(target, SLASHING))
    # 11 halved 5, doubled 10 — not 11 doubled 22 and halved 11.
    assert strike(fighter(), target, HIT).damage_dealt == 10


def test_rage_resists_before_vulnerability_doubles(strike: Strike) -> None:
    target = rager()
    target.attach(Vulnerable(target, SLASHING))
    # 11 resisted 5, doubled 10: the two do not cancel on odd damage.
    assert strike(fighter(), target, HIT).damage_dealt == 10


def test_rage_uncanny_dodge_and_vulnerability(strike: Strike) -> None:
    target = dodger(rager())
    target.attach(Vulnerable(target, SLASHING))
    # 11 halved 5, resisted 2, doubled 4.
    assert strike(fighter(), target, HIT).damage_dealt == 4
    assert target.hp == 56


def test_rage_and_uncanny_dodge(strike: Strike) -> None:
    target = dodger(rager())
    # 11 halved 5, resisted 2.
    assert strike(fighter(), target, HIT).damage_dealt == 2
    assert not target.economy.can_spend(ActionCost.REACTION)


@pytest.mark.parametrize(
    ("rages", "dodges", "taken"),
    [(False, True, 4), (True, False, 4), (True, True, 2)],
    ids=["dodge", "rage", "rage-and-dodge"],
)
def test_a_flat_reduction_comes_before_the_halvings(
    strike: Strike, rages: bool, dodges: bool, taken: int
) -> None:
    target = rager() if rages else dummy()
    if dodges:
        dodger(target)
    target.attach(Reduces(target, 3))
    # 11 - 3 = 8, then halved 4 (once) or 2 (twice).
    assert strike(fighter(), target, HIT).damage_dealt == taken


def test_a_reduction_past_the_damage_leaves_nothing_to_halve(strike: Strike) -> None:
    target = dodger()
    target.attach(Reduces(target, 12))
    # 11 - 12 floors at 0, and half of nothing is nothing.
    assert strike(fighter(), target, HIT).damage_dealt == 0
    assert target.hp == 60


def test_a_reduction_is_doubled_by_vulnerability_after_it(strike: Strike) -> None:
    target = dummy()
    target.attach(Reduces(target, 3))
    target.attach(Vulnerable(target, SLASHING))
    # 11 - 3 = 8, doubled 16.
    assert strike(fighter(), target, HIT).damage_dealt == 16


def test_immunity_to_the_weapon_leaves_the_rider(strike: Strike) -> None:
    attacker, target = fighter(), dummy()
    attacker.attach(Flaming(attacker))
    target.attach(Immune(target, SLASHING))
    # 11 Slashing is ignored; Flaming's 5 Fire lands.
    assert strike(attacker, target, [*HIT, 5]).damage_dealt == 5


def test_a_mixed_hit_halved_then_resisted_by_type(strike: Strike) -> None:
    attacker, target = fighter(), dodger(rager())
    attacker.attach(Flaming(attacker))
    # Greatsword 2 + 2 + 4 = 8 Slashing, Flaming 6 Fire: 14 halved to 7, spread
    # 4 Slashing and 3 Fire in proportion (`docs/decisions.md` § w1e); Rage
    # resists the Slashing to 2. 2 + 3 = 5.
    assert strike(attacker, target, [10, 2, 2, 6]).damage_dealt == 5


def test_resistance_and_vulnerability_on_different_types(strike: Strike) -> None:
    attacker, target = fighter(), rager()
    attacker.attach(Searing(attacker))
    target.attach(Vulnerable(target, FIRE))
    # 11 Slashing resisted 5; Searing's 2 Fire doubled 4. 9.
    assert strike(attacker, target, HIT).damage_dealt == 9


def test_two_resistances_to_one_type_count_once(strike: Strike) -> None:
    target = rager()
    target.attach(Resists(target, SLASHING))
    # 11 resisted once: 5.
    assert strike(fighter(), target, HIT).damage_dealt == 5


def test_two_halvings_both_halve(strike: Strike) -> None:
    target = dodger()
    target.attach(Halves(target))
    # 11 halved 5, halved again 2 (`docs/decisions.md` § w1e).
    assert strike(fighter(), target, HIT).damage_dealt == 2


@pytest.mark.parametrize(
    ("outcome", "taken"), [(SaveOutcome.SUCCESS, 3), (SaveOutcome.FAILURE, 6)]
)
def test_save_for_half_then_rage_resistance(outcome: SaveOutcome, taken: int) -> None:
    target = rager()
    # 13 Slashing: halved 6 and resisted 3 on a success; resisted 6 on a failure.
    dealt = save_for_half(target, {SLASHING: 13}, rng=ScriptedRng([]), outcome=outcome)
    assert dealt == taken


def test_save_for_half_then_vulnerability() -> None:
    target = dummy()
    target.attach(Vulnerable(target, FIRE))
    # 13 Fire halved 6, doubled 12.
    taken = save_for_half(
        target, {FIRE: 13}, rng=ScriptedRng([]), outcome=SaveOutcome.SUCCESS
    )
    assert taken == 12


@pytest.mark.parametrize(
    ("raging", "faces", "taken"),
    [(True, [4, 9], 3), (False, [4], 13)],
    ids=["raging", "not-raging"],
)
def test_rages_strength_save_advantage_feeds_save_for_half(
    raging: bool, faces: list[int], taken: int
) -> None:
    target = (
        rager()
        if raging
        else creature("Barbarian", cell=1, strength=16, ac=None, saves=_STR_CON)
    )
    # Strength save +3 +3 = +6 against DC 15. Raging: Advantage, max(4, 9) + 6 =
    # 15 succeeds, 13 Slashing halved 6, resisted 3. Not raging: 4 + 6 = 10
    # fails, 13 taken whole.
    save = saving_throw(target, ability=Ability.STRENGTH, dc=15, rng=ScriptedRng(faces))
    dealt = save_for_half(
        target, {SLASHING: 13}, rng=ScriptedRng([]), outcome=save.outcome
    )
    assert dealt == taken


def test_immunity_is_taken_out_before_a_reduction_and_a_halving() -> None:
    target = dummy()
    target.attach(Immune(target, FIRE))
    target.attach(Reduces(target, 3))
    target.attach(Halves(target))
    # 10 Fire is gone first, so the reduction meets only 9 Slashing: 6, halved 3.
    taken = resolve_damage(target, {FIRE: 10, SLASHING: 9}, rng=ScriptedRng([]))
    assert taken == 3


@pytest.mark.parametrize(
    ("dodges", "temp_after", "hp_after"),
    [(False, 0, 58), (True, 1, 60)],
    ids=["rage", "rage-and-dodge"],
)
def test_temporary_hit_points_take_what_the_defences_leave(
    strike: Strike, dodges: bool, temp_after: int, hp_after: int
) -> None:
    target = rager(temp_hp=3)
    if dodges:
        dodger(target)
    # Rage: 11 resisted 5, 3 off the temporary hit points, 2 off 60. Rage and
    # Uncanny Dodge: 11 halved 5, resisted 2, all of it off the 3.
    strike(fighter(), target, HIT)
    assert (target.temp_hp, target.hp) == (temp_after, hp_after)
