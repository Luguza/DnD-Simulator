"""A saving throw's halving meeting resistance, vulnerability, immunity, a
reduction, another halving and Rage.

A successful save halves in the halvings step, with every other halving
(`docs/decisions.md` § w1g), so it comes after a reduction and before
resistance and vulnerability.
"""

import pytest

from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import save_for_half, saving_throw
from dndsim.rules.enums import Ability, DamageType, SaveOutcome
from golden_harness import ScriptedRngFactory
from interaction_fixtures import (
    Halve,
    Immune,
    Reduce,
    Resist,
    Vulnerable,
    creature,
    dummy,
    rage,
)

FIRE = DamageType.FIRE
SUCCESS = SaveOutcome.SUCCESS
FAILURE = SaveOutcome.FAILURE


def take(target: Creature, amounts: dict[DamageType, int], outcome: SaveOutcome) -> int:
    return save_for_half(target, amounts, rng=ScriptedRng([]), outcome=outcome)


@pytest.mark.parametrize(
    ("resist", "vulnerable", "outcome", "amount", "taken"),
    [
        # 22 halved: 11; resisted: 5.
        (True, False, SUCCESS, 22, 5),
        # 22 halved: 11; doubled: 22.
        (False, True, SUCCESS, 22, 22),
        # 23 resisted: 11; doubled: 22.
        (True, True, FAILURE, 23, 22),
        # 23 halved: 11; resisted: 5; doubled: 10.
        (True, True, SUCCESS, 23, 10),
    ],
)
def test_a_saves_halving_then_resistance_then_vulnerability(
    resist: bool, vulnerable: bool, outcome: SaveOutcome, amount: int, taken: int
) -> None:
    target = dummy()
    if resist:
        target.attach(Resist(target, FIRE))
    if vulnerable:
        target.attach(Vulnerable(target, FIRE))
    assert take(target, {FIRE: amount}, outcome) == taken
    assert target.hp == 60 - taken


def test_a_reduction_before_a_saves_halving_before_vulnerability() -> None:
    target = dummy()
    target.attach(Reduce(target))
    target.attach(Vulnerable(target, FIRE))
    # 28 - 3 = 25; halved: 12; doubled: 24.
    assert take(target, {FIRE: 28}, SUCCESS) == 24


def test_a_saves_halving_and_another_halving_halve_twice() -> None:
    target = dummy()
    target.attach(Halve(target))
    # 22 -> 11 -> 5.
    assert take(target, {FIRE: 22}, SUCCESS) == 5


def test_a_saves_halving_spread_over_two_types_then_one_resisted() -> None:
    target = dummy()
    target.attach(Resist(target, DamageType.COLD))
    # 9 fire + 6 cold = 15, halved: 7, spread 9 : 6 as 4 fire and 3 cold; the
    # cold resisted: 4 + 1 = 5.
    assert take(target, {FIRE: 9, DamageType.COLD: 6}, SUCCESS) == 5


def test_immunity_leads_a_reduction_on_a_failed_save() -> None:
    target = dummy()
    target.attach(Immune(target, DamageType.POISON))
    target.attach(Reduce(target))
    # Poison 10 is gone; the reduction takes 3 of the fire 10.
    assert take(target, {FIRE: 10, DamageType.POISON: 10}, FAILURE) == 7


def test_rages_advantage_makes_the_save_that_rage_then_resists(
    scripted_rng: ScriptedRngFactory,
) -> None:
    target = creature("Barbarian")
    rage(target)
    # Strength save, not proficient: max(5, 14) + 3 = 17 meets DC 15.
    result = saving_throw(
        target, ability=Ability.STRENGTH, dc=15, rng=scripted_rng([5, 14])
    )
    assert result.outcome is SUCCESS
    assert result.total == 17
    # 21 bludgeoning halved by the save: 10; resisted by Rage: 5.
    assert take(target, {DamageType.BLUDGEONING: 21}, result.outcome) == 5


def test_without_rage_the_same_dice_fail_the_save(
    scripted_rng: ScriptedRngFactory,
) -> None:
    target = creature("Barbarian")
    # One die: 5 + 3 = 8 fails DC 15, and 21 bludgeoning is taken whole.
    result = saving_throw(
        target, ability=Ability.STRENGTH, dc=15, rng=scripted_rng([5])
    )
    assert result.outcome is FAILURE
    assert take(target, {DamageType.BLUDGEONING: 21}, result.outcome) == 21
