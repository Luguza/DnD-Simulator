"""Danger Sense (XPHB 52): "You have Advantage on Dexterity saving throws unless you
have the Incapacitated condition."

The Barbarian has 14 (+2) in Dexterity and 10 in the rest, and no saving throw
proficiency.
"""

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import saving_throw
from dndsim.features.classes.barbarian.danger_sense import DangerSense
from dndsim.rules.enums import Ability
from golden_harness import ScriptedRngFactory
from interaction_fixtures import creature


def barbarian() -> Creature:
    owner = creature("Barbarian", dexterity=14)
    owner.attach(DangerSense(owner))
    return owner


def test_a_dexterity_save_has_advantage(scripted_rng: ScriptedRngFactory) -> None:
    # The higher of 4 and 11: 11 + 2 = 13.
    rng = scripted_rng([4, 11])
    save = saving_throw(barbarian(), ability=Ability.DEXTERITY, dc=13, rng=rng)
    assert save.total == 13
    assert rng.exhausted


def test_another_save_has_none(scripted_rng: ScriptedRngFactory) -> None:
    # One d20: 4 + 0 = 4.
    save = saving_throw(
        barbarian(), ability=Ability.CONSTITUTION, dc=13, rng=scripted_rng([4])
    )
    assert save.total == 4


def test_incapacitated_has_none_until_it_ends(
    scripted_rng: ScriptedRngFactory,
) -> None:
    owner = barbarian()
    incapacitated = Incapacitated(owner)
    owner.effects.apply(incapacitated)
    # One d20: 4 + 2 = 6.
    save = saving_throw(owner, ability=Ability.DEXTERITY, dc=13, rng=scripted_rng([4]))
    assert save.total == 6
    owner.effects.remove(incapacitated)
    # Two again: 11 + 2 = 13.
    save = saving_throw(
        owner, ability=Ability.DEXTERITY, dc=13, rng=scripted_rng([4, 11])
    )
    assert save.total == 13
