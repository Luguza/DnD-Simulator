"""Large Form (XPHB 192): "you can change your size to Large as a Bonus Action [...].
This transformation lasts for 10 minutes [...]. For that duration, you have Advantage on
Strength checks, and your Speed increases by 10 feet. Once you use this trait, you can't
use it again until you finish a Long Rest."

The Goliath is level 5 with 10 in every score and a Speed of 30 feet. Its size stays
Medium (`LargeForm.NEEDS_HOOK`).
"""

from gate_fixtures import arm, hero_of, takes
from mastery_fixtures import HERO, at, seated

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.features.species.goliath.large_form import Enlarged, LargeForm
from dndsim.rules.enums import Ability, ActionCost, RecoveryTrigger
from golden_harness import ScriptedRngFactory
from interaction_fixtures import dummy


def enlarged() -> tuple[Creature, bool]:
    """The Goliath once it has taken the Bonus Action, and whether it could a second
    time."""
    hero = hero_of(5)
    world = seated([hero], [dummy()])
    hero.economy.turn_started(hero.speed_ft)
    policy = arm(hero, world, [Entry(LargeForm.ID, move="hold")], LargeForm)
    assert takes(world, hero, policy) == LargeForm.ID
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    hero.economy.grant(ActionCost.BONUS_ACTION)
    return hero, takes(world, hero, policy) is not None


def check(hero: Creature, rng: ScriptedRngFactory, ability: Ability, *d20s: int) -> int:
    rolled = rng(d20s)
    total = ability_check(hero, ability, skill="athletics", dc=10, rng=rolled).total
    assert rolled.exhausted
    return total


def test_once_until_a_long_rest() -> None:
    hero, again = enlarged()
    assert not again
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert not hero.resources.can_spend(LargeForm.ID)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert hero.resources.can_spend(LargeForm.ID)


def test_10_feet_more_speed_from_this_turn_on() -> None:
    hero, _ = enlarged()
    # 30 + 10, to walk this turn too.
    assert hero.speed_ft == 40
    assert hero.economy.movement_ft == 40


def test_advantage_on_strength_checks_alone(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = enlarged()
    # The better of 4 and 15, and one d20 for Dexterity.
    assert check(hero, scripted_rng, Ability.STRENGTH, 4, 15) == 15
    assert check(hero, scripted_rng, Ability.DEXTERITY, 4) == 4


def test_for_10_minutes(scripted_rng: ScriptedRngFactory) -> None:
    hero = hero_of(5)
    world = seated([hero], [dummy()])
    hero.economy.turn_started(hero.speed_ft)
    policy = arm(hero, world, [Entry(LargeForm.ID, move="hold")], LargeForm)
    takes(world, hero, policy)
    # 10 minutes are 100 rounds: 30 + 10 feet to the last of them, then 30.
    at(world, 100, HERO)
    assert hero.speed_ft == 40
    at(world, 101, HERO)
    assert hero.speed_ft == 30
    assert not any(isinstance(effect, Enlarged) for effect in hero.effects)
    assert check(hero, scripted_rng, Ability.STRENGTH, 4) == 4
