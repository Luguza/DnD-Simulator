"""Mage Slayer (XPHB 205): "Concentration Breaker. When you damage a creature that is
Concentrating, it has Disadvantage on the saving throw it makes to maintain
Concentration. Guarded Mind. If you fail an Intelligence, a Wisdom, or a Charisma
saving throw, you can cause yourself to succeed instead. Once you use this benefit, you
can't use it again until you finish a Short or Long Rest."

Everybody is level 5 with 10 in each ability but the hero's Strength, 16: a longsword at
+6 against AC 15, so a 9 hits, for 1d8 + 3. A save is the d20 alone against DC 15.
"""

import pytest
from mastery_fixtures import HERO, fighter, give, seated

from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.observers import observe
from dndsim.engine.saves import saving_throw
from dndsim.engine.world import World
from dndsim.features.feats.mage_slayer import MageSlayer
from dndsim.hooks.contexts import ConcentrationCheckContext, SavingThrowContext
from dndsim.hooks.definitions import ON_OBSERVED_TEST
from dndsim.rules.enums import Ability, RecoveryTrigger, SaveOutcome
from golden_harness import Strike
from weapon_fixtures import LONGSWORD


def fight(*, declines: bool = False) -> tuple[World, Creature, Creature, Creature]:
    """The hero, its ally and the mage they both reach."""
    hero = fighter("Hero", LONGSWORD, seat=HERO, strength=16)
    ally = fighter("Ally", LONGSWORD, strength=16, cell=2)
    mage = fighter("Mage", cell=1)
    world = seated([hero, ally], [mage])
    give(hero, world, MageSlayer, declines=declines)
    return world, hero, ally, mage


def concentrates_badly(mage: Creature) -> bool:
    """Whether the Constitution save `mage` is about to make to keep its
    Concentration has Disadvantage."""
    ctx = ConcentrationCheckContext(creature=mage, dc=10, damage_taken=8)
    observe(ON_OBSERVED_TEST, ctx, mage)
    ctx.close()
    return ctx.had_disadvantage


def save(hero: Creature, d20: int, ability: Ability = Ability.WISDOM) -> SaveOutcome:
    return saving_throw(hero, ability=ability, dc=15, rng=ScriptedRng([d20])).outcome


def test_the_hero_s_damage_breaks_concentration_once(strike: Strike) -> None:
    _, hero, _, mage = fight()
    assert not concentrates_badly(mage)
    # 5 + 3 = 8.
    assert strike(hero, mage, [9, 5]).damage_dealt == 8
    assert concentrates_badly(mage)
    assert not concentrates_badly(mage)


def test_a_miss_or_an_ally_s_damage_does_not(strike: Strike) -> None:
    _, hero, ally, mage = fight()
    # 8 + 6 = 14 misses.
    strike(hero, mage, [8])
    assert not concentrates_badly(mage)
    strike(ally, mage, [9, 5])
    assert not concentrates_badly(mage)
    # The save is for the last damage, which is the ally's.
    strike(hero, mage, [9, 5])
    strike(ally, mage, [9, 5])
    assert not concentrates_badly(mage)


def test_no_other_save_of_the_creature_s_is_touched(strike: Strike) -> None:
    _, hero, _, mage = fight()
    strike(hero, mage, [9, 5])
    ctx = SavingThrowContext(
        creature=mage, ability=Ability.CONSTITUTION, dc=10, imposed_by=hero
    )
    observe(ON_OBSERVED_TEST, ctx, mage)
    ctx.close()
    assert not ctx.had_disadvantage


@pytest.mark.parametrize(
    "ability", [Ability.INTELLIGENCE, Ability.WISDOM, Ability.CHARISMA]
)
def test_one_failed_mental_save_a_rest_succeeds(ability: Ability) -> None:
    _, hero, _, _ = fight()
    assert save(hero, 14, ability) is SaveOutcome.SUCCESS
    assert save(hero, 14, ability) is SaveOutcome.FAILURE
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert save(hero, 14, ability) is SaveOutcome.SUCCESS


def test_it_is_kept_on_a_success_for_another_save_and_when_declined() -> None:
    _, hero, _, _ = fight()
    assert save(hero, 15) is SaveOutcome.SUCCESS
    assert save(hero, 14, Ability.DEXTERITY) is SaveOutcome.FAILURE
    assert hero.resources.can_spend(MageSlayer.ID)
    _, hero, _, _ = fight(declines=True)
    assert save(hero, 14) is SaveOutcome.FAILURE
    assert hero.resources.can_spend(MageSlayer.ID)
