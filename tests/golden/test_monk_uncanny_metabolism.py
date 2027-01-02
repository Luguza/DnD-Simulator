"""Uncanny Metabolism (XPHB 102): "When you roll Initiative, you can regain all expended
Focus Points. When you do so, roll your Martial Arts die, and regain a number of Hit
Points equal to your Monk level plus the number rolled. Once you use this feature, you
can't use it again until you finish a Long Rest."

The Monk of `monk_fixtures.py` is level 5, with five Focus Points, a d8, and 20 of its
60 hit points. Each Initiative is a d20 and a tiebreak; the d8 is on the world's script.
"""

from collections.abc import Iterable

import pytest

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import roll_initiative
from dndsim.features.classes.monk.uncanny_metabolism import UncannyMetabolism
from dndsim.rules.enums import RecoveryTrigger
from golden_harness import ScriptedRngFactory
from monk_fixtures import fight, points

GATE = UncannyMetabolism.ID


def begun(
    scripted_rng: ScriptedRngFactory,
    *,
    spent: int = 3,
    hp: int = 20,
    rolls: Iterable[int] = (),
    entries: Iterable[Entry] | None = None,
) -> Creature:
    """The Monk once it has rolled Initiative, with `spent` points expended."""
    _, hero, _ = fight(UncannyMetabolism, rolls=rolls, entries=entries)
    hero.hp = hp
    if spent:
        hero.resources.spend("monk.monks_focus", spent)
    roll_initiative(hero, rng=scripted_rng([10, 1]))
    return hero


def test_the_points_come_back_and_it_heals(scripted_rng: ScriptedRngFactory) -> None:
    hero = begun(scripted_rng, rolls=[6])
    # 5 - 3 + 3, and 20 + 6 + 5 = 31.
    assert (points(hero), hero.hp) == (5, 31)


def test_once_until_a_long_rest(scripted_rng: ScriptedRngFactory) -> None:
    hero = begun(scripted_rng, rolls=[6, 1])
    hero.resources.spend("monk.monks_focus", 2)
    roll_initiative(hero, rng=scripted_rng([10, 1]))
    # 5 - 2, and 31 as before.
    assert (points(hero), hero.hp) == (3, 31)
    hero.resources.recover(RecoveryTrigger.SHORT_REST)
    hero.resources.spend("monk.monks_focus", 2)
    roll_initiative(hero, rng=scripted_rng([10, 1]))
    # A Short Rest brings back the five points, less 2, and no use.
    assert (points(hero), hero.hp) == (3, 31)
    hero.resources.recover(RecoveryTrigger.LONG_REST)
    hero.resources.spend("monk.monks_focus", 2)
    roll_initiative(hero, rng=scripted_rng([10, 1]))
    # All five, and 31 + 1 + 5 = 37.
    assert (points(hero), hero.hp) == (5, 37)


@pytest.mark.parametrize(
    ("expended", "after"),
    [
        ("3", (5, 31)),  # Worth it: 20 + 6 + 5.
        ("4", (2, 20)),  # 5 - 3 left, and nothing healed.
    ],
)
def test_only_for_as_many_points_as_the_policy_asks(
    scripted_rng: ScriptedRngFactory, expended: str, after: tuple[int, int]
) -> None:
    rows = [Entry(GATE, with_=(("expended", expended),))]
    rolls = [6] if after[1] > 20 else []
    hero = begun(scripted_rng, rolls=rolls, entries=rows)
    assert (points(hero), hero.hp) == after


def test_for_the_healing_alone(scripted_rng: ScriptedRngFactory) -> None:
    rows = [Entry(GATE, with_=(("expended", "0"),))]
    hero = begun(scripted_rng, spent=0, rolls=[6], entries=rows)
    # 20 + 6 + 5.
    assert hero.hp == 31
    whole = begun(scripted_rng, spent=0, hp=60, entries=rows)
    # Nothing to regain, and the use is kept.
    assert whole.resources[GATE].current == 1


@pytest.mark.parametrize("entries", [None, []])
def test_not_with_all_points_or_when_the_policy_declines(
    scripted_rng: ScriptedRngFactory, entries: list[Entry] | None
) -> None:
    hero = begun(scripted_rng, spent=0, entries=entries)
    # 20 as before, and the one use.
    assert (hero.hp, hero.resources[GATE].current) == (20, 1)
