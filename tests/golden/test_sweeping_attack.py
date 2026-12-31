"""Sweeping Attack (XPHB 95): "Choose another creature within 5 feet of the original
target and within your reach. If the original attack roll would hit the second
creature, it takes damage equal to the number you roll on your Superiority Die. The
damage is of the same type dealt by the original attack."

The Battle Master is level 5: +6 with a longsword against AC 15, so a 9 hits, for
1d8 + 3 Slashing; and four d8s. The Superiority Die is on the world's script.
"""

import pytest
from battle_master_fixtures import battle_master, dice, fight, one

from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.features.classes.fighter.battle_master.sweeping_attack import (
    SweepingAttack,
)
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import WEAPON, Immune
from weapon_fixtures import DAGGER


def pair(
    *die: int, beside: tuple[int, int] = (1, 1), ac: int = 15, hp: int = 60
) -> tuple[Creature, Creature, Creature]:
    """The Battle Master, the creature it hits, and the one at `beside`."""
    foe, second = one("Foe", hp=hp), one("Second", ac=ac)
    second.position = Cell(*beside)
    _, hero, _ = fight(SweepingAttack, rolls=die, foes=[foe, second])
    return hero, foe, second


def test_the_second_creature_takes_the_die(strike: Strike) -> None:
    hero, foe, second = pair(4)
    # 5 + 3 = 8 to the first alone, and 60 - 4 = 56.
    assert strike(hero, foe, [9, 5]).parts_by_source == {WEAPON: 8}
    assert (foe.hp, second.hp) == (52, 56)
    assert dice(hero) == 3


def test_a_critical_hit_does_not_double_the_die(strike: Strike) -> None:
    hero, foe, second = pair(4)
    # 5 + 6 + 3 = 14: 60 - 14 = 46, and 60 - 4 = 56.
    strike(hero, foe, [20, 5, 6])
    assert (foe.hp, second.hp) == (46, 56)


@pytest.mark.parametrize(
    ("ac", "d20", "faces", "die", "hp"),
    [
        # 10 + 6 = 16 meets 16: 60 - 4 = 56. 9 + 6 = 15 does not.
        (16, 10, (5,), (4,), 56),
        (16, 9, (5,), (), 60),
        # 20 + 6 = 26 is under 30, but a natural 20 hits.
        (30, 20, (5, 6), (4,), 56),
    ],
)
def test_the_original_roll_has_to_hit_it_too(
    strike: Strike,
    ac: int,
    d20: int,
    faces: tuple[int, ...],
    die: tuple[int, ...],
    hp: int,
) -> None:
    hero, foe, second = pair(*die, ac=ac)
    strike(hero, foe, [d20, *faces])
    assert second.hp == hp
    # Expended either way.
    assert dice(hero) == 3


def test_the_damage_is_of_the_attack_s_type(strike: Strike) -> None:
    hero, foe, second = pair(4)
    second.attach(Immune(second, DamageType.SLASHING))
    strike(hero, foe, [9, 5])
    # None of the 4.
    assert second.hp == 60


@pytest.mark.parametrize(
    "beside",
    # 5 feet from the first and 10 from the Battle Master; and the other way round.
    [(2, 0), (-1, 0)],
)
def test_beside_the_first_and_within_reach(
    strike: Strike, beside: tuple[int, int]
) -> None:
    hero, foe, second = pair(beside=beside)
    strike(hero, foe, [9, 5])
    assert second.hp == 60
    assert dice(hero) == 4


def test_not_on_a_ranged_attack(strike: Strike) -> None:
    second = one("Second")
    second.position = Cell(0, 1)
    world, hero, foe = fight(
        SweepingAttack,
        hero=battle_master(weapon=DAGGER),
        foes=[one("Foe"), second],
    )
    foe.position = Cell(0, 2)
    # Thrown at 10 feet, past the second creature, which is beside both: two d20s,
    # and 2 + 3 = 5.
    strike(hero, foe, [9, 9, 2], world=world)
    assert (foe.hp, second.hp) == (55, 60)
    assert dice(hero) == 4


def test_a_first_target_that_dies_is_swept_past(strike: Strike) -> None:
    hero, foe, second = pair(4, hp=8)
    # 5 + 3 = 8, all it has; 60 - 4 = 56.
    strike(hero, foe, [9, 5])
    assert foe.dead
    assert second.hp == 56


def test_not_when_the_policy_declines(strike: Strike) -> None:
    second = one("Second")
    second.position = Cell(1, 1)
    _, hero, foe = fight(SweepingAttack, foes=[one("Foe"), second], entries=[])
    # 5 + 3 = 8 to the first, and none of the 60 from the second.
    strike(hero, foe, [9, 5])
    assert second.hp == 60
    assert dice(hero) == 4
