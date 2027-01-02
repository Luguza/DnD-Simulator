"""Gnomish Cunning (XPHB 191): "You have Advantage on Intelligence, Wisdom, and Charisma
saving throws."

The Gnome has 10 in each score and no proficiency in a save.
"""

import pytest

from dndsim.engine.saves import saving_throw
from dndsim.features.species.gnome.gnomish_cunning import GnomishCunning
from dndsim.rules.enums import Ability
from golden_harness import ScriptedRngFactory
from interaction_fixtures import creature


@pytest.mark.parametrize(
    ("ability", "faces", "total"),
    [
        (Ability.INTELLIGENCE, [4, 11], 11),
        (Ability.WISDOM, [4, 11], 11),
        (Ability.CHARISMA, [4, 11], 11),
        (Ability.STRENGTH, [4], 4),
        (Ability.DEXTERITY, [4], 4),
        (Ability.CONSTITUTION, [4], 4),
    ],
)
def test_advantage_with_three_abilities(
    scripted_rng: ScriptedRngFactory, ability: Ability, faces: list[int], total: int
) -> None:
    hero = creature("Hero")
    hero.attach(GnomishCunning(hero))
    save = saving_throw(hero, ability=ability, dc=12, rng=scripted_rng(faces))
    # The higher of 4 and 11, or the one d20.
    assert save.total == total
