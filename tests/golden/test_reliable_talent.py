"""Reliable Talent (XPHB 130): on a check with a skill proficiency, "you can treat
a d20 roll of 9 or lower as a 10".

The Rogue is level 7 with Dexterity 16: +3, and proficiency +3 with Stealth.
"""

from types import MappingProxyType

import pytest

from dndsim.conditions.poisoned import Poisoned
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock
from dndsim.engine.d20 import ability_check
from dndsim.features.classes.rogue.reliable_talent import ReliableTalent
from dndsim.rules.enums import Ability
from golden_harness import ScriptedRngFactory


def rogue() -> Creature:
    scores = dict.fromkeys(Ability, 10) | {Ability.DEXTERITY: 16}
    owner = Creature(
        name="Rogue",
        stats=StatBlock(
            abilities=MappingProxyType(scores),
            max_hp=45,
            level=7,
            skills=frozenset({"stealth"}),
        ),
        position=Cell(0, 0),
    )
    owner.attach(ReliableTalent(owner))
    return owner


@pytest.mark.parametrize(
    ("skill", "d20", "total"),
    [
        ("stealth", 1, 16),  # 10 + 3 + 3
        ("stealth", 9, 16),  # 10 + 3 + 3
        ("stealth", 10, 16),  # 10 + 3 + 3
        ("stealth", 11, 17),  # 11 + 3 + 3
        ("acrobatics", 9, 12),  # not proficient: 9 + 3
    ],
)
def test_a_low_roll_with_a_proficient_skill_is_a_10(
    scripted_rng: ScriptedRngFactory, skill: str, d20: int, total: int
) -> None:
    check = ability_check(
        rogue(), Ability.DEXTERITY, skill=skill, dc=16, rng=scripted_rng([d20])
    )
    assert check == (total >= 16, total)


def test_the_roll_disadvantage_leaves_is_floored(
    scripted_rng: ScriptedRngFactory,
) -> None:
    owner = rogue()
    owner.effects.apply(Poisoned(owner))
    # Disadvantage: the lower of 15 and 4, which counts as 10: 10 + 3 + 3 = 16.
    check = ability_check(
        owner, Ability.DEXTERITY, skill="stealth", dc=16, rng=scripted_rng([15, 4])
    )
    assert check == (True, 16)
