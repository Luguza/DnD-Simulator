"""Evasion (XPHB 129): of a Dexterity save for half damage, none on a success and
half on a failure, unless Incapacitated.

The Rogue has 10 in every ability and no save proficiency, so a save is the d20
against DC 15. The damage is 29 Fire: half of it, rounded down, is 14.
"""

import pytest

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import force_save, save_for_half
from dndsim.features.classes.rogue.evasion import Evasion
from dndsim.rules.enums import Ability, DamageType, SaveOutcome
from interaction_fixtures import creature


def rogue() -> Creature:
    owner = creature("Rogue", level=7)
    owner.attach(Evasion(owner))
    return owner


def burnt(target: Creature, d20: int, ability: Ability = Ability.DEXTERITY) -> int:
    """What a Fireball of 29 costs `target`, which rolls `d20` to save."""
    (save,) = force_save(
        creature("Mage"),
        [target],
        ability=ability,
        dc=15,
        rng=ScriptedRng([d20]),
        halves_damage=True,
    )
    assert save.damage_share is not None
    return save_for_half(
        target, {DamageType.FIRE: 29}, rng=ScriptedRng([]), share=save.damage_share
    )


def test_a_success_takes_nothing() -> None:
    assert burnt(rogue(), 15) == 0


def test_a_failure_takes_half() -> None:
    # 29 // 2 = 14.
    assert burnt(rogue(), 14) == 14


@pytest.mark.parametrize(("d20", "taken"), [(15, 14), (14, 29)])
def test_incapacitated_it_takes_what_anyone_does(d20: int, taken: int) -> None:
    # A success takes half, 29 // 2 = 14, and a failure all 29.
    target = rogue()
    target.effects.apply(Incapacitated(target))
    assert burnt(target, d20) == taken


@pytest.mark.parametrize(("d20", "taken"), [(15, 14), (14, 29)])
def test_another_save_for_half_is_not_evaded(d20: int, taken: int) -> None:
    # A success takes half, 29 // 2 = 14, and a failure all 29.
    assert burnt(rogue(), d20, Ability.CONSTITUTION) == taken


def test_a_dexterity_save_that_halves_nothing_is_left_alone() -> None:
    (save,) = force_save(
        creature("Mage"),
        [rogue()],
        ability=Ability.DEXTERITY,
        dc=15,
        rng=ScriptedRng([14]),
    )
    assert save.outcome is SaveOutcome.FAILURE
    assert save.damage_share is None
