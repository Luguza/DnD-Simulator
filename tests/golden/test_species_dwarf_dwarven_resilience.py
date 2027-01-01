"""Dwarven Resilience (XPHB 188): "You have Resistance to Poison damage. You also have
Advantage on saving throws you make to avoid or end the Poisoned condition."

The Dwarf has 60 hit points and 10 in each score, with no proficiency in a save.
"""

from collections.abc import Sequence
from typing import Any

import pytest

from dndsim.actions.base import Action
from dndsim.conditions.poisoned import Poisoned
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import RepeatSave
from dndsim.engine.damage import resolve_damage
from dndsim.engine.saves import saving_throw
from dndsim.engine.turn import take_turn
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.features.species.dwarf.dwarven_resilience import DwarvenResilience
from dndsim.hooks.contexts import Against
from dndsim.rules.enums import Ability, Condition, DamageType, SaveRepeat
from golden_harness import ScriptedRngFactory
from interaction_fixtures import creature
from monk_fixtures import fight, one


class Idle:
    """Takes no Command."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


@pytest.mark.parametrize(
    ("damage_type", "left"), [(DamageType.POISON, 53), (DamageType.FIRE, 45)]
)
def test_half_of_poison_damage(
    scripted_rng: ScriptedRngFactory, damage_type: DamageType, left: int
) -> None:
    hero = creature("Hero")
    hero.attach(DwarvenResilience(hero))
    resolve_damage(hero, {damage_type: 15}, rng=scripted_rng([]))
    # 60 - 15 // 2, or 60 - 15.
    assert hero.hp == left


@pytest.mark.parametrize(
    ("condition", "faces", "total"),
    [(Condition.POISONED, [4, 11], 11), (Condition.FRIGHTENED, [4], 4)],
)
def test_advantage_against_poisoned_alone(
    scripted_rng: ScriptedRngFactory,
    condition: Condition,
    faces: list[int],
    total: int,
) -> None:
    hero = creature("Hero")
    hero.attach(DwarvenResilience(hero))
    save = saving_throw(
        hero,
        ability=Ability.CONSTITUTION,
        dc=12,
        rng=scripted_rng(faces),
        against=Against("test.venom", frozenset({condition})),
    )
    # The higher of 4 and 11, or the one d20.
    assert save.total == total


def test_none_on_a_save_against_no_condition(scripted_rng: ScriptedRngFactory) -> None:
    hero = creature("Hero")
    hero.attach(DwarvenResilience(hero))
    save = saving_throw(
        hero, ability=Ability.CONSTITUTION, dc=12, rng=scripted_rng([4])
    )
    # One d20.
    assert save.total == 4


def test_advantage_on_the_save_that_ends_it(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(DwarvenResilience, hero=one("Hero"), foes=[one("Foe")])
    repeat = RepeatSave(Ability.CONSTITUTION, 12, SaveRepeat.TURN_END)
    hero.effects.apply(Poisoned(hero, caster=foe, repeat_save=repeat))
    # 12 makes the DC, and 4 alone would not.
    take_turn(world, hero, 1, policy=Idle(), rng=scripted_rng([4, 12]))
    assert not hero.has_condition(Condition.POISONED)


def test_the_profile() -> None:
    declared = DwarvenResilience.BUFF_PROFILE
    assert declared.of(DwarvenResilience(creature("Hero"))) == Perturbation(
        damage_taken=Resistance(frozenset({DamageType.POISON}))
    )
