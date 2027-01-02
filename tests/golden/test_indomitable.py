"""Indomitable (XPHB 92): "If you fail a saving throw, you can reroll it with a bonus
equal to your Fighter level. You must use the new roll, and you can't use this feature
again until you finish a Long Rest. You can use this feature twice before a Long Rest
starting at level 13 and three times before a Long Rest starting at level 17."

The Fighter has 10 in every score and no saving throw proficiency, and is level 9 unless
told otherwise. The saves are Wisdom ones against DC 15.
"""

import pytest
from gate_fixtures import Doomed, arm, hero_of
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.dying import death_save
from dndsim.engine.saves import SaveResult, saving_throw
from dndsim.features.classes.fighter.champion.heroic_warrior import HeroicWarrior
from dndsim.features.classes.fighter.indomitable import Indomitable
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.rules.enums import Ability, RecoveryTrigger, SaveOutcome
from golden_harness import ScriptedRngFactory


def fighter(level: int = 9, *, declines: bool = False) -> Creature:
    hero = hero_of(level)
    gates = ["heroic_inspiration.save"] + ([] if declines else [Indomitable.ID])
    entries = [Entry(gate) for gate in gates]
    arm(hero, seated([hero], []), entries, Indomitable, HeroicWarrior)
    return hero


def save(hero: Creature, scripted_rng: ScriptedRngFactory, *faces: int) -> SaveResult:
    """A save that rolls every one of `faces`."""
    rng = scripted_rng(faces)
    result = saving_throw(hero, ability=Ability.WISDOM, dc=15, rng=rng)
    assert rng.exhausted
    return result


@pytest.mark.parametrize(
    ("level", "again", "total", "outcome"),
    [
        (9, 6, 15, SaveOutcome.SUCCESS),
        (9, 5, 14, SaveOutcome.FAILURE),
        (12, 3, 15, SaveOutcome.SUCCESS),
        (9, 1, 10, SaveOutcome.FAILURE),
    ],
)
def test_a_failed_save_is_rolled_again_with_the_level(
    scripted_rng: ScriptedRngFactory,
    level: int,
    again: int,
    total: int,
    outcome: SaveOutcome,
) -> None:
    # 14 fails by 1. 6 + 9 = 15, 5 + 9 = 14, 3 + 12 = 15; and 1 + 9 = 10, worse
    # than the 14, is the roll that counts.
    result = save(fighter(level), scripted_rng, 14, again)
    assert (result.total, result.outcome) == (total, outcome)


@pytest.mark.parametrize(
    ("level", "uses"), [(9, 1), (12, 1), (13, 2), (16, 2), (17, 3), (20, 3)]
)
def test_the_uses_until_a_long_rest(
    scripted_rng: ScriptedRngFactory, level: int, uses: int
) -> None:
    hero = fighter(level)
    # 15 succeeds, and uses none.
    save(hero, scripted_rng, 15)
    for _ in range(uses):
        # 1 fails, and so does it again.
        save(hero, scripted_rng, 1, 1)
    # None left: one d20, and a Short Rest brings none back.
    assert save(hero, scripted_rng, 1).total == 1
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    assert save(hero, scripted_rng, 1).total == 1
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    assert hero.resources[Indomitable.ID].current == uses


def test_a_death_saving_throw_too(scripted_rng: ScriptedRngFactory) -> None:
    hero = fighter()
    hero.hp = 0
    # 9 fails against 10; 2 + 9 = 11.
    result = death_save(hero, rng=scripted_rng([9, 2]))
    assert (result.total, result.successes, result.failures) == (11, 1, 0)


def test_not_spent_on_a_failure_no_roll_changes(
    scripted_rng: ScriptedRngFactory,
) -> None:
    hero = fighter()
    hero.attach(Doomed(hero))
    # 18, declared a failure: no second d20.
    assert save(hero, scripted_rng, 18).outcome is SaveOutcome.FAILURE
    assert hero.resources[Indomitable.ID].current == 1


def test_the_policy_may_decline(scripted_rng: ScriptedRngFactory) -> None:
    # One d20: 1.
    assert save(fighter(declines=True), scripted_rng, 1).total == 1


@pytest.mark.parametrize(
    ("faces", "total", "left"), [((3, 15), 15, 1), ((3, 4, 6), 15, 0)]
)
def test_after_heroic_inspiration_has_rerolled(
    scripted_rng: ScriptedRngFactory, faces: tuple[int, ...], total: int, left: int
) -> None:
    hero = fighter()
    hero.effects.apply(HeroicInspiration(hero))
    # 3 fails. Rerolled, a 15 succeeds; a 4 fails, and 6 + 9 = 15.
    assert save(hero, scripted_rng, *faces).total == total
    assert hero.resources[Indomitable.ID].current == left
