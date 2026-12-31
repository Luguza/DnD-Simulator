"""Ambush (XPHB 94): "When you make a Dexterity (Stealth) check or an Initiative roll,
you can expend one Superiority Die and add the die to the roll, unless you have the
Incapacitated condition."

The Battle Master is level 5 with Dexterity 10, +0, and four d8s (XPHB 93). Every die
is on the check's own script, the d8 before the d20.
"""

import pytest
from battle_master_fixtures import dice, fight

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.engine.turn import roll_initiative
from dndsim.features.classes.fighter.battle_master.ambush import Ambush
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    SUPERIORITY,
)
from dndsim.rules.enums import Ability


def initiative(hero: Creature, *faces: int) -> int:
    # The last draw is the tiebreak's.
    rng = ScriptedRng([*faces, 1])
    key = roll_initiative(hero, rng=rng)
    assert rng.exhausted
    return key.initiative


def test_the_die_on_an_initiative_roll() -> None:
    _, hero, _ = fight(Ambush)
    # 12 + 5 = 17.
    assert initiative(hero, 5, 12) == 17
    assert dice(hero) == 3


def test_the_die_on_a_stealth_check() -> None:
    _, hero, _ = fight(Ambush)
    rng = ScriptedRng([5, 12])
    # 12 + 5 = 17 meets 17.
    check = ability_check(hero, Ability.DEXTERITY, skill="Stealth", dc=17, rng=rng)
    assert check.succeeded
    assert check.total == 17
    assert dice(hero) == 3


@pytest.mark.parametrize(
    ("ability", "skill"),
    [(Ability.DEXTERITY, "Acrobatics"), (Ability.STRENGTH, "Stealth")],
)
def test_no_other_check_has_it(ability: Ability, skill: str) -> None:
    _, hero, _ = fight(Ambush)
    rng = ScriptedRng([12])
    # The d20 alone is rolled, and all 4 dice are left.
    ability_check(hero, ability, skill=skill, dc=10, rng=rng)
    assert rng.exhausted
    assert dice(hero) == 4


def test_not_while_incapacitated() -> None:
    _, hero, _ = fight(Ambush)
    hero.effects.apply(Incapacitated(hero))
    # Incapacitated has Disadvantage on Initiative: the lower of 12 and 9.
    assert initiative(hero, 12, 9) == 9
    assert dice(hero) == 4


def test_not_without_a_die_nor_when_not_wanted() -> None:
    _, spent, _ = fight(Ambush)
    spent.resources.spend(SUPERIORITY, 4)
    # 12 + 0 = 12, with 4 - 4 = 0 dice left, and with all 4 kept.
    assert initiative(spent, 12) == 12
    _, hero, _ = fight(Ambush, entries=[])
    assert initiative(hero, 12) == 12
    assert dice(hero) == 4
