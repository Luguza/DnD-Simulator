"""Tactical Mind (XPHB 91): "When you fail an ability check, you can expend a use of
your Second Wind to push yourself toward success. Rather than regaining Hit Points, you
roll 1d10 and add the number rolled to the ability check, potentially turning it into a
success. If the check still fails, this use of Second Wind isn't expended."

The Fighter is level 5 with Strength 16 (+3), no skill, three uses of Second Wind and 10
hit points left. The checks are Strength (Athletics) ones against DC 15.
"""

import pytest
from gate_fixtures import Doomed, arm, hero_of
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import CheckResult, ability_check
from dndsim.engine.turn import roll_initiative
from dndsim.features.classes.fighter.champion.heroic_warrior import HeroicWarrior
from dndsim.features.classes.fighter.second_wind import SecondWind
from dndsim.features.classes.fighter.tactical_mind import TacticalMind
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.rules.enums import Ability
from golden_harness import ScriptedRngFactory


def fighter(*, declines: bool = False) -> Creature:
    hero = hero_of(5, strength=16)
    hero.hp = 10
    gates = ["heroic_inspiration.check"] + ([] if declines else [TacticalMind.ID])
    features = (SecondWind, TacticalMind, HeroicWarrior)
    arm(hero, seated([hero], []), [Entry(gate) for gate in gates], *features)
    return hero


def check(hero: Creature, scripted_rng: ScriptedRngFactory, *faces: int) -> CheckResult:
    """A check that rolls every one of `faces`."""
    rng = scripted_rng(faces)
    result = ability_check(hero, Ability.STRENGTH, skill="athletics", dc=15, rng=rng)
    assert rng.exhausted
    return result


def uses(hero: Creature) -> int:
    return hero.resources[SecondWind.ID].current


def test_a_d10_turns_the_failure_and_expends_a_use(
    scripted_rng: ScriptedRngFactory,
) -> None:
    hero = fighter()
    # 5 + 3 = 8 fails; + 7 = 15 succeeds, and nothing is healed.
    assert check(hero, scripted_rng, 5, 7) == (True, 15)
    assert (uses(hero), hero.hp) == (2, 10)


def test_no_use_is_expended_if_it_still_fails(
    scripted_rng: ScriptedRngFactory,
) -> None:
    hero = fighter()
    # 5 + 3 + 6 = 14.
    assert check(hero, scripted_rng, 5, 6) == (False, 14)
    assert uses(hero) == 3


def test_nothing_on_a_success(scripted_rng: ScriptedRngFactory) -> None:
    hero = fighter()
    # 12 + 3 = 15, with no d10 rolled.
    assert check(hero, scripted_rng, 12) == (True, 15)
    assert uses(hero) == 3


def test_nothing_without_a_use(scripted_rng: ScriptedRngFactory) -> None:
    hero = fighter()
    hero.resources.spend(SecondWind.ID, 3)
    # 5 + 3 = 8, with no d10 rolled.
    assert check(hero, scripted_rng, 5) == (False, 8)


def test_the_policy_may_decline(scripted_rng: ScriptedRngFactory) -> None:
    hero = fighter(declines=True)
    # 5 + 3 = 8.
    assert check(hero, scripted_rng, 5) == (False, 8)
    assert uses(hero) == 3


def test_not_on_a_failure_no_die_changes(scripted_rng: ScriptedRngFactory) -> None:
    hero = fighter()
    hero.attach(Doomed(hero))
    # 5 + 3 = 8, declared a failure.
    assert check(hero, scripted_rng, 5) == (False, 8)


def test_initiative_has_nothing_to_fail(scripted_rng: ScriptedRngFactory) -> None:
    hero = fighter()
    # 1 + 0 = 1, and the tiebreak.
    rng = scripted_rng([1, 1])
    assert roll_initiative(hero, rng=rng).initiative == 1
    assert uses(hero) == 3


@pytest.mark.parametrize(
    ("faces", "total", "left"), [((5, 12), 15, 3), ((5, 4, 8), 15, 2)]
)
def test_after_heroic_inspiration_has_rerolled(
    scripted_rng: ScriptedRngFactory, faces: tuple[int, ...], total: int, left: int
) -> None:
    hero = fighter()
    hero.effects.apply(HeroicInspiration(hero))
    # 5 + 3 = 8 fails. Rerolled, 12 + 3 = 15 needs no d10; 4 + 3 = 7 does, and
    # 7 + 8 = 15.
    assert check(hero, scripted_rng, *faces) == (True, total)
    assert uses(hero) == left
