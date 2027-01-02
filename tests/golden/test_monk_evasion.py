"""Evasion, the Monk's (XPHB 103): "When you're subjected to an effect that allows you
to make a Dexterity saving throw to take only half damage, you instead take no damage if
you succeed on the saving throw and only half damage if you fail. You don't benefit
from this feature if you have the Incapacitated condition."

The Monk here has 10 in every ability and no save proficiency, so a save is the d20
against DC 15. The damage is 29 Fire: half of it, rounded down, is 14.
"""

import pytest

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import force_save, save_for_half
from dndsim.features.classes.monk.evasion import Evasion
from dndsim.rules.enums import Ability, DamageType
from interaction_fixtures import creature


def evasive() -> Creature:
    owner = creature("Monk", level=7)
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


def test_none_on_a_success_and_half_on_a_failure() -> None:
    assert burnt(evasive(), 15) == 0
    # 29 // 2 = 14.
    assert burnt(evasive(), 14) == 14


@pytest.mark.parametrize(("d20", "taken"), [(15, 14), (14, 29)])
def test_incapacitated_it_takes_what_anyone_does(d20: int, taken: int) -> None:
    # A success takes half, 29 // 2 = 14, and a failure all 29.
    target = evasive()
    target.effects.apply(Incapacitated(target))
    assert burnt(target, d20) == taken


@pytest.mark.parametrize(("d20", "taken"), [(15, 14), (14, 29)])
def test_another_save_for_half_is_not_evaded(d20: int, taken: int) -> None:
    # A success takes half, 29 // 2 = 14, and a failure all 29.
    assert burnt(evasive(), d20, Ability.CONSTITUTION) == taken
