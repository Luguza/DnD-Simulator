"""Primal Knowledge (XPHB 52): "while your Rage is active, [...] whenever you make an
ability check using one of the following skills, you can make it as a Strength check
even if it normally uses a different ability: Acrobatics, Intimidation, Perception,
Stealth, or Survival." A Strength check in a Rage has Advantage (XPHB 51).

The Barbarian is level 5 (proficiency +3) with Strength 16 (+3) and 10 in the rest.
"""

from types import MappingProxyType

import pytest

from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock
from dndsim.engine.d20 import ability_check
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.primal_knowledge import PrimalKnowledge
from dndsim.rules.enums import Ability
from golden_harness import ScriptedRngFactory
from interaction_fixtures import rage


def barbarian(*, dexterity: int = 10, raging: bool = True) -> Creature:
    scores = dict.fromkeys(Ability, 10) | {
        Ability.STRENGTH: 16,
        Ability.DEXTERITY: dexterity,
    }
    owner = Creature(
        name="Barbarian",
        stats=StatBlock(
            abilities=MappingProxyType(scores),
            max_hp=40,
            level=5,
            skills=frozenset({"perception"}),
        ),
        position=Cell(0, 0),
    )
    if raging:
        rage(owner)
    owner.attach(PrimalKnowledge(owner))
    return owner


@pytest.mark.parametrize(
    ("ability", "skill", "total"),
    [
        (Ability.DEXTERITY, "acrobatics", 14),
        (Ability.CHARISMA, "intimidation", 14),
        (Ability.WISDOM, "perception", 17),  # and proficiency +3
        (Ability.DEXTERITY, "stealth", 14),
        (Ability.WISDOM, "survival", 14),
    ],
)
def test_the_five_skills_take_strength_and_its_advantage(
    scripted_rng: ScriptedRngFactory, ability: Ability, skill: str, total: int
) -> None:
    # The higher of 4 and 11, and Strength: 11 + 3 = 14.
    rng = scripted_rng([4, 11])
    check = ability_check(barbarian(), ability, skill=skill, dc=10, rng=rng)
    assert check == (True, total)
    assert rng.exhausted


def test_another_skill_does_not(scripted_rng: ScriptedRngFactory) -> None:
    # One d20, 11 + 0 = 11.
    check = ability_check(
        barbarian(), Ability.WISDOM, skill="insight", dc=10, rng=scripted_rng([11])
    )
    assert check == (True, 11)


def test_a_strength_check_gains_nothing_more(scripted_rng: ScriptedRngFactory) -> None:
    # Rage's own Advantage, 11, and Strength once: 14.
    check = ability_check(
        barbarian(),
        Ability.STRENGTH,
        skill="intimidation",
        dc=10,
        rng=scripted_rng([4, 11]),
    )
    assert check == (True, 14)


def test_nothing_without_a_rage_or_once_it_ends(
    scripted_rng: ScriptedRngFactory,
) -> None:
    calm, ended = barbarian(raging=False), barbarian()
    active = active_rage(ended)
    assert active is not None
    ended.effects.remove(active)
    for owner in (calm, ended):
        # One d20, 11 + 0 = 11.
        check = ability_check(
            owner, Ability.WISDOM, skill="survival", dc=10, rng=scripted_rng([11])
        )
        assert check == (True, 11)


def test_a_better_ability_is_kept(scripted_rng: ScriptedRngFactory) -> None:
    # "you can": Dexterity 18 is +4, for Strength's +3. One d20, 11 + 4 = 15.
    check = ability_check(
        barbarian(dexterity=18),
        Ability.DEXTERITY,
        skill="stealth",
        dc=10,
        rng=scripted_rng([11]),
    )
    assert check == (True, 15)


def test_an_equal_ability_gains_the_advantage_alone(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # Dexterity 16 is +3, as Strength is: the higher of 4 and 11, 11 + 3 = 14.
    check = ability_check(
        barbarian(dexterity=16),
        Ability.DEXTERITY,
        skill="acrobatics",
        dc=10,
        rng=scripted_rng([4, 11]),
    )
    assert check == (True, 14)
