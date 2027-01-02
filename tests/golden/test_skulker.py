"""Skulker (XPHB 208): "You have Blindsight with a range of 10 feet. [...] gaining
Advantage on any Dexterity (Stealth) check you make as part of the Hide action during
combat."

The hero has 10 in every ability, so a check is the d20 alone.
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.conditions.blinded import Blinded
from dndsim.conditions.invisible import Invisible
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.features.feats.skulker import Skulker
from dndsim.rules.enums import Ability


def skulker() -> Creature:
    hero = fighter("Hero", seat=HERO)
    hero.attach(Skulker(hero))
    return hero


def check(hero: Creature, ability: Ability, skill: str, *faces: int) -> int:
    rng = ScriptedRng(faces)
    result = ability_check(hero, ability, skill=skill, dc=10, rng=rng)
    assert rng.exhausted
    return result.total


@pytest.mark.parametrize(
    ("cell", "sees"),
    [
        # 10 feet, and 15.
        (2, True),
        (3, False),
    ],
)
def test_it_sees_within_10_feet_without_its_eyes(cell: int, sees: bool) -> None:
    hero, foe = skulker(), fighter("Foe", cell=cell)
    seated([hero], [foe])
    foe.effects.apply(Invisible(foe))
    assert hero.can_see(foe) is sees
    hero.effects.apply(Blinded(hero))
    assert hero.can_see(foe) is sees


def test_a_longer_blindsight_is_kept() -> None:
    hero = fighter("Hero")
    hero.blindsight_ft = 30
    hero.attach(Skulker(hero))
    # 30 feet is more than 10.
    assert hero.blindsight_ft == 30


def test_a_stealth_check_has_advantage() -> None:
    # The higher of 4 and 15.
    assert check(skulker(), Ability.DEXTERITY, "stealth", 4, 15) == 15


@pytest.mark.parametrize(
    ("ability", "skill"),
    [
        (Ability.DEXTERITY, "acrobatics"),
        (Ability.STRENGTH, "stealth"),
    ],
)
def test_no_other_check_has(ability: Ability, skill: str) -> None:
    # One d20, 4, and nothing added.
    assert check(skulker(), ability, skill, 4) == 4
