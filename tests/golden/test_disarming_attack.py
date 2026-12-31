"""Disarming Attack (XPHB 95): "Add the Superiority Die roll to the attack's damage
roll. The target must succeed on a Strength saving throw or drop one object of your
choice that it's holding, with the object landing in its space."

The Battle Master is level 5: +6 with a longsword against AC 15, so a 9 hits, for
1d8 + 3; four d8s; and a DC of 8 + 3 + 3 = 14, which the foe's d20 alone is held to,
on the world's script.
"""

import pytest
from battle_master_fixtures import dice, fight, one

from dndsim.apl.apl import Entry
from dndsim.core.geometry import Cell
from dndsim.creatures.stats import Weapon
from dndsim.features.classes.fighter.battle_master.disarming_attack import (
    DisarmingAttack,
)
from golden_harness import Strike
from interaction_fixtures import WEAPON
from weapon_fixtures import DAGGER, GREATSWORD, SHORTSWORD


@pytest.mark.parametrize(
    ("d20", "held", "dropped"),
    [(13, (), ((GREATSWORD, Cell(1, 0)),)), (14, (GREATSWORD,), ())],
)
def test_a_hit_has_the_die_and_a_strength_save_against_14(
    strike: Strike,
    d20: int,
    held: tuple[Weapon, ...],
    dropped: tuple[tuple[Weapon, Cell], ...],
) -> None:
    armed = one("Foe", weapon=GREATSWORD)
    _, hero, foe = fight(DisarmingAttack, rolls=[d20], foes=[armed])
    # 5 + 3 = 8, and 4.
    struck = strike(hero, foe, [9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, DisarmingAttack.ID: 4}
    assert foe.held == held
    # In its space, one cell away.
    assert foe.dropped == dropped
    assert dice(hero) == 3


@pytest.mark.parametrize(
    ("hand", "falls", "stays"),
    [("main", SHORTSWORD, DAGGER), ("other", DAGGER, SHORTSWORD)],
)
def test_one_weapon_falls_and_the_other_stays(
    strike: Strike, hand: str, falls: Weapon, stays: Weapon
) -> None:
    armed = one("Foe", weapon=SHORTSWORD)
    armed.off_hand = DAGGER
    entry = Entry(DisarmingAttack.ID, with_=(("drops", hand),))
    _, hero, foe = fight(DisarmingAttack, rolls=[13], foes=[armed], entries=[entry])
    strike(hero, foe, [9, 5, 4])
    assert foe.dropped == ((falls, Cell(1, 0)),)
    assert foe.held == (stays,)


def test_the_weapon_that_stays_keeps_its_hand(strike: Strike) -> None:
    armed = one("Foe", weapon=SHORTSWORD)
    armed.off_hand = DAGGER
    _, hero, foe = fight(DisarmingAttack, rolls=[13], foes=[armed])
    strike(hero, foe, [9, 5, 4])
    assert (foe.weapon, foe.off_hand) == (None, DAGGER)


def test_an_empty_hand_chosen_leaves_the_other_s(strike: Strike) -> None:
    entry = Entry(DisarmingAttack.ID, with_=(("drops", "other"),))
    armed = one("Foe", weapon=DAGGER)
    _, hero, foe = fight(DisarmingAttack, rolls=[13], foes=[armed], entries=[entry])
    strike(hero, foe, [9, 5, 4])
    assert foe.held == ()


def test_a_foe_that_holds_nothing_drops_nothing(strike: Strike) -> None:
    _, hero, foe = fight(DisarmingAttack, rolls=[13])
    # 5 + 3 + 4 = 12.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    assert foe.dropped == ()


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    _, hero, foe = fight(DisarmingAttack, rolls=[14])
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 5, 6, 4, 2])
    assert struck.parts_by_source == {WEAPON: 14, DisarmingAttack.ID: 6}


def test_not_when_the_policy_declines(strike: Strike) -> None:
    _, hero, foe = fight(DisarmingAttack, entries=[])
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert dice(hero) == 4
