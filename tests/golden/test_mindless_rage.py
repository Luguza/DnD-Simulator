"""Mindless Rage (XPHB 54): "You have Immunity to the Charmed and Frightened
conditions while your Rage is active. If you're Charmed or Frightened when you enter
your Rage, the condition ends on you." No number is worked out here.
"""

import pytest
from mastery_fixtures import FOES, HERO, seated

from dndsim.conditions.base import SourcedCondition
from dndsim.conditions.charmed import Charmed
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.poisoned import Poisoned
from dndsim.creatures.creature import Creature
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.berserker.mindless_rage import MindlessRage
from dndsim.rules.enums import Condition
from interaction_fixtures import creature, rage


def fight() -> tuple[Creature, Creature]:
    hero = creature("Barbarian", strength=16, ac=None, level=6)
    foe = creature("Foe", cell=1)
    hero.initiative, foe.initiative = HERO, FOES
    seated([hero], [foe])
    hero.attach(MindlessRage(hero))
    return hero, foe


@pytest.mark.parametrize("condition", [Charmed, Frightened])
def test_a_rage_keeps_both_conditions_off(condition: type[SourcedCondition]) -> None:
    hero, foe = fight()
    rage(hero)
    assert hero.effects.apply(condition(hero, caster=foe)) is None
    assert not hero.conditions
    # And no longer once it has ended.
    active = active_rage(hero)
    assert active is not None
    hero.effects.remove(active)
    hero.effects.apply(condition(hero, caster=foe))
    assert hero.conditions == condition.CONDITIONS


def test_entering_a_rage_ends_them_and_no_other_condition() -> None:
    hero, foe = fight()
    # Two creatures frighten it: "the condition ends".
    hero.effects.apply(Frightened(hero, caster=foe))
    hero.effects.apply(Frightened(hero, caster=creature("Other", cell=2)))
    hero.effects.apply(Charmed(hero, caster=foe))
    hero.effects.apply(Poisoned(hero))
    assert hero.conditions == {
        Condition.FRIGHTENED,
        Condition.CHARMED,
        Condition.POISONED,
    }
    rage(hero)
    assert hero.conditions == {Condition.POISONED}


def test_another_condition_still_lands_in_a_rage() -> None:
    hero, _ = fight()
    rage(hero)
    hero.effects.apply(Poisoned(hero))
    assert hero.conditions == {Condition.POISONED}
