"""Psi-Bolstered Knack (XPHB 135): "If you fail an ability check using a skill or tool
with which you have proficiency, you can roll one Psionic Energy Die and add the
number rolled to the check, potentially turning failure into success. The die is
expended only if the roll then succeeds."

The Soulknife is level 5 with six d8s, Dexterity 16 (+3) and proficiency (+3) in
Stealth alone. The checks are Dexterity ones against DC 15, unless another is given.
"""

from gate_fixtures import Doomed

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import CheckResult, ability_check
from dndsim.engine.turn import roll_initiative
from dndsim.features.classes.rogue.soulknife.psi_bolstered_knack import (
    PsiBolsteredKnack,
)
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY
from dndsim.rules.enums import Ability
from soulknife_fixtures import dice, fight, soulknife


def sneaky(entries: list[Entry] | None = None, *, level: int = 5) -> Creature:
    hero = soulknife(level=level, skills=frozenset({"stealth"}))
    fight(PsiBolsteredKnack, hero=hero, entries=entries)
    return hero


def check(
    hero: Creature, *faces: int, skill: str = "stealth", dc: int = 15
) -> CheckResult:
    """A check that rolls every one of `faces`."""
    rng = ScriptedRng(faces)
    result = ability_check(hero, Ability.DEXTERITY, skill=skill, dc=dc, rng=rng)
    assert rng.exhausted
    return result


def test_a_die_turns_the_failure_and_is_expended() -> None:
    hero = sneaky()
    # 5 + 6 = 11 fails; + 4 = 15 succeeds.
    assert check(hero, 5, 4) == (True, 15)
    assert dice(hero) == 5


def test_no_die_is_expended_if_it_still_fails() -> None:
    hero = sneaky()
    # 11 + 3 = 14.
    assert check(hero, 5, 3) == (False, 14)
    assert dice(hero) == 6


def test_a_success_needs_none() -> None:
    hero = sneaky()
    # 9 + 6 = 15.
    assert check(hero, 9) == (True, 15)
    assert dice(hero) == 6


def test_only_with_a_skill_it_is_proficient_in() -> None:
    # 5 + 3 = 8.
    assert check(sneaky(), 5, skill="acrobatics") == (False, 8)


def test_no_die_is_rolled_that_could_not_help() -> None:
    hero = sneaky()
    # 1 + 6 = 7 is 9 short of 16, and 8 short of 15, which an 8 makes up.
    assert check(hero, 1, dc=16) == (False, 7)
    assert check(hero, 1, 8) == (True, 15)
    assert dice(hero) == 5


def test_a_d10_at_level_11() -> None:
    # 1 + 3 + 4 = 8 is 9 short of 17.
    hero = sneaky(level=11)
    assert check(hero, 1, 9, dc=17) == (True, 17)
    # Eight, less one.
    assert dice(hero) == 7


def test_not_on_a_failure_no_die_changes() -> None:
    hero = sneaky()
    hero.attach(Doomed(hero))
    # 5 + 6 = 11, declared a failure.
    assert check(hero, 5) == (False, 11)


def test_initiative_has_nothing_to_fail() -> None:
    hero = sneaky()
    # 1 + 3 = 4, and the tiebreak.
    assert roll_initiative(hero, rng=ScriptedRng([1, 1])).initiative == 4
    assert dice(hero) == 6


def test_nothing_without_a_die_nor_when_the_policy_declines() -> None:
    spent = sneaky()
    spent.resources.spend(ENERGY, 6)
    # 5 + 6 = 11, both times.
    assert check(spent, 5) == (False, 11)
    assert check(sneaky(entries=[]), 5) == (False, 11)
