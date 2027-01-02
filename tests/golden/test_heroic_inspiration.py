"""Heroic Inspiration (XPHB 368): "If you (a player character) have Heroic Inspiration,
you can expend it to reroll any die immediately after rolling it, and you must use the
new roll. If you gain Heroic Inspiration but already have it, it's lost unless you give
it to a player character who lacks it."

The hero is level 5 with Strength 16: a greatsword at +6 for 2d6 + 3 against AC 15 and
60 hit points, so an 8 misses and a 9 hits. Its saves are Wisdom ones, + 0, and its
checks Strength (Athletics) ones, + 3, against DC 15. It has Heroic Inspiration.
"""

from typing import Any

import pytest
from gate_fixtures import Doomed, arm, hero_of
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.engine.dying import death_save
from dndsim.engine.saves import saving_throw
from dndsim.engine.turn import roll_initiative
from dndsim.features.classes.fighter.champion.heroic_warrior import HeroicWarrior
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.hooks.contexts import (
    DamageBag,
    SpellDamageRollContext,
    SpellDamageRolledContext,
)
from dndsim.hooks.definitions import ON_SPELL_DAMAGE_ROLLED
from dndsim.rules.enums import Ability, DamageType, Outcome
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import dummy
from weapon_fixtures import GREATSWORD

D20_TESTS = ("attack", "save", "check")


def fight(*on: str) -> tuple[Creature, Creature]:
    """The hero, whose policy expends it on the rolls named; and the foe."""
    hero, foe = hero_of(5, strength=16, weapon=GREATSWORD), dummy()
    entries = [Entry(f"heroic_inspiration.{roll}") for roll in on]
    arm(hero, seated([hero], [foe]), entries, HeroicWarrior)
    hero.effects.apply(HeroicInspiration(hero))
    return hero, foe


def has(hero: Creature) -> bool:
    return any(isinstance(effect, HeroicInspiration) for effect in hero.effects)


def save(hero: Creature, scripted_rng: ScriptedRngFactory, *faces: int) -> int:
    rng = scripted_rng(faces)
    total = saving_throw(hero, ability=Ability.WISDOM, dc=15, rng=rng).total
    assert rng.exhausted
    return total


def check(hero: Creature, scripted_rng: ScriptedRngFactory, *faces: int) -> int:
    rng = scripted_rng(faces)
    result = ability_check(hero, Ability.STRENGTH, skill="athletics", dc=15, rng=rng)
    assert rng.exhausted
    return result.total


@pytest.mark.parametrize("natural", [8, 1])
def test_an_attack_that_misses_is_rolled_again(strike: Strike, natural: int) -> None:
    hero, foe = fight(*D20_TESTS)
    # 8 + 6 = 14 misses, as a 1 does; 9 + 6 = 15 hits, for 4 + 5 + 3 = 12.
    assert strike(hero, foe, [natural, 9, 4, 5]).damage_dealt == 12
    # It is expended: the next miss stands.
    assert not has(hero)
    assert strike(hero, foe, [8]).outcome is Outcome.MISS


def test_the_new_roll_is_used_though_it_is_worse(strike: Strike) -> None:
    hero, foe = fight(*D20_TESTS)
    # 8 misses, and the 1 is the roll.
    assert strike(hero, foe, [8, 1]).outcome is Outcome.CRITICAL_MISS


@pytest.mark.parametrize("natural", [9, 19])
def test_a_hit_is_not_rolled_again(strike: Strike, natural: int) -> None:
    hero, foe = fight(*D20_TESTS)
    # 4 + 5 + 3 = 12, and it is kept.
    assert strike(hero, foe, [natural, 4, 5]).damage_dealt == 12
    assert has(hero)


def test_a_20_hits_any_armour_class(strike: Strike) -> None:
    hero, _ = fight(*D20_TESTS)
    # 20 + 6 = 26 against AC 30: four d6, 1 + 1 + 1 + 1 + 3 = 7.
    assert strike(hero, dummy(ac=30), [20, 1, 1, 1, 1]).damage_dealt == 7
    assert has(hero)


def test_a_failed_saving_throw(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight(*D20_TESTS)
    # 15 succeeds and keeps it; 14 fails and is rolled again; 14 stands.
    assert save(hero, scripted_rng, 15) == 15
    assert save(hero, scripted_rng, 14, 16) == 16
    assert save(hero, scripted_rng, 14) == 14


def test_a_failed_death_saving_throw(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight(*D20_TESTS)
    hero.hp = 0
    # 9 fails against 10, and a 10 succeeds.
    result = death_save(hero, rng=scripted_rng([9, 10]))
    assert (result.successes, result.failures) == (1, 0)


def test_a_failed_ability_check(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight(*D20_TESTS)
    # 12 + 3 = 15 succeeds and keeps it; 11 + 3 = 14 fails, and 13 + 3 = 16.
    assert check(hero, scripted_rng, 12) == 15
    assert check(hero, scripted_rng, 11, 13) == 16
    assert not has(hero)


@pytest.mark.parametrize(
    ("on", "faces", "initiative"),
    [("initiative", (10, 17), 17), ("initiative", (11,), 11), ("check", (1,), 1)],
)
def test_initiative_below_the_average(
    scripted_rng: ScriptedRngFactory,
    on: str,
    faces: tuple[int, ...],
    initiative: int,
) -> None:
    hero, _ = fight(on)
    # A d20 averages 10.5: a 10 is rolled again and an 11 is not, nor a 1 unless
    # the policy says so. The last face is the tiebreak.
    rng = scripted_rng([*faces, 1])
    assert roll_initiative(hero, rng=rng).initiative == initiative
    assert rng.exhausted


@pytest.mark.parametrize(
    ("faces", "dealt", "kept"),
    [
        # A d6 averages 3.5. The 1 becomes a 6: 6 + 3 + 3 = 12.
        ((9, 3, 1, 6), 12, False),
        # A Critical Hit's lowest, the 1, becomes a 2: 3 + 4 + 2 + 5 + 3 = 17.
        ((20, 3, 4, 1, 5, 2), 17, False),
        # Neither is below it: 4 + 5 + 3 = 12.
        ((9, 4, 5), 12, True),
    ],
)
def test_a_damage_die(
    strike: Strike, faces: tuple[int, ...], dealt: int, kept: bool
) -> None:
    hero, foe = fight("damage")
    assert strike(hero, foe, list(faces)).damage_dealt == dealt
    assert has(hero) is kept


def test_no_damage_die_unless_the_policy_says_so(strike: Strike) -> None:
    hero, foe = fight(*D20_TESTS)
    # 1 + 1 + 3 = 5.
    assert strike(hero, foe, [9, 1, 1]).damage_dealt == 5
    assert has(hero)


class Bolt:
    name = "Bolt"
    level = 0


def test_a_spell_s_damage_die() -> None:
    hero, foe = fight("damage")
    bag, rng = DamageBag(), ScriptedRng([2, 6, 5])
    spell: dict[str, Any] = {
        "caster": hero,
        "spell": Bolt(),
        "slot_level": 0,
        "targets": (foe,),
    }
    building = SpellDamageRollContext(damage=bag, **spell)
    building.stamp("engine.spell", None)
    bag.add(dice="2d6", damage_type=DamageType.FIRE)
    building.close()
    rolled = SpellDamageRolledContext(thrown=bag.throw(rng, critical=False), **spell)
    hero.dispatch(ON_SPELL_DAMAGE_ROLLED, rolled)
    # Of 2 and 6, the 2 becomes a 5: 6 + 5 = 11.
    assert rolled.thrown.amounts() == {DamageType.FIRE: 11}
    assert not has(hero)


def test_the_policy_says_on_what(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    hero, foe = fight("save")
    # The miss and the 1 + 3 = 4 stand; the 1 on a save becomes a 20.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    assert check(hero, scripted_rng, 1) == 4
    assert save(hero, scripted_rng, 1, 20) == 20


def test_not_expended_on_a_failure_no_roll_changes(
    scripted_rng: ScriptedRngFactory,
) -> None:
    hero, _ = fight(*D20_TESTS)
    hero.attach(Doomed(hero))
    # 18 and 18 + 3 = 21, declared failures.
    assert save(hero, scripted_rng, 18) == 18
    assert check(hero, scripted_rng, 18) == 21
    assert has(hero)


def test_a_second_one_is_lost(scripted_rng: ScriptedRngFactory) -> None:
    hero, _ = fight(*D20_TESTS)
    hero.effects.apply(HeroicInspiration(hero))
    # The 1 becomes a 2, and the next 1 stands.
    assert save(hero, scripted_rng, 1, 2) == 2
    assert save(hero, scripted_rng, 1) == 1
