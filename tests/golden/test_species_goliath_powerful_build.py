"""Powerful Build (XPHB 192): "You have Advantage on any ability check you make to end
the Grappled condition."

The Goliath has 10 in every score, so its check is the d20.
"""

from gate_fixtures import hero_of

from dndsim.actions.unarmed import EscapeGrapple, Grappling
from dndsim.conditions.grappled import Grappled
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.features.species.goliath.powerful_build import PowerfulBuild
from dndsim.rules.enums import Ability, Condition
from golden_harness import ScriptedRngFactory
from interaction_fixtures import dummy


def held() -> tuple[Creature, Creature]:
    """The Goliath, Grappled with an escape DC of 13, and the grappler."""
    hero, foe = hero_of(5), dummy()
    hero.attach(PowerfulBuild(hero))
    hero.economy.turn_started(hero.speed_ft)
    hero.effects.apply(Grappled(hero, caster=foe))
    foe.effects.apply(Grappling(foe, target=hero, escape_dc=13))
    return hero, foe


def test_the_better_of_two_d20s_escapes(scripted_rng: ScriptedRngFactory) -> None:
    hero, foe = held()
    rng = scripted_rng([2, 13])
    assert EscapeGrapple(hero, foe).execute(rng=rng)
    assert rng.exhausted
    assert not hero.has_condition(Condition.GRAPPLED)


def test_and_12_twice_does_not(scripted_rng: ScriptedRngFactory) -> None:
    hero, foe = held()
    assert not EscapeGrapple(hero, foe).execute(rng=scripted_rng([12, 12]))
    assert hero.has_condition(Condition.GRAPPLED)


def test_no_other_check(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = held()
    # One d20, for the same skill against nothing.
    check = ability_check(
        hero, Ability.STRENGTH, skill="athletics", dc=13, rng=scripted_rng([5])
    )
    assert check.total == 5
