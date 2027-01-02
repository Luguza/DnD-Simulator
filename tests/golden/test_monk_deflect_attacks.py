"""Deflect Attacks (XPHB 102): "When an attack roll hits you and its damage includes
Bludgeoning, Piercing, or Slashing damage, you can take a Reaction to reduce the
attack's total damage against you. The reduction equals 1d10 plus your Dexterity
modifier and Monk level. If you reduce the damage to 0, you can expend 1 Focus Point to
redirect some of the attack's force. If you do so, choose a creature you can see within
5 feet of yourself if the attack was a melee attack or a creature you can see within 60
feet of yourself that isn't behind Total Cover if the attack was a ranged attack. That
creature must succeed on a Dexterity saving throw or take damage equal to two rolls of
your Martial Arts die plus your Dexterity modifier. The damage is the same type dealt by
the attack."

The Monk of `monk_fixtures.py` has AC 13, 60 hit points and five Focus Points; the
reduction is 1d10 + 3 + 5, the DC 13 and the damage redirected 2d8 + 3. The foe has +3
to hit and adds nothing: a longsword deals 1d8 Slashing. The d10, the foe's save and the
2d8 are on the world's script. A Longbow is Heavy, so its d20 is the lower of two.
"""

from collections.abc import Iterable
from dataclasses import replace
from typing import Any

import pytest

from dndsim.apl.apl import Entry
from dndsim.conditions.blinded import Blinded
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.monk.deflect_attacks import DeflectAttacks
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost, DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import Flaming, Immune, Resists
from monk_fixtures import MONK_TABLES, fight, monk, one, points
from weapon_fixtures import LONGBOW, LONGSWORD

GREAT = replace(LONGSWORD, damage=Dice(2, 8))
"""2d8, which the reduction does not always cover."""


def deflecting(
    rolls: Iterable[int] = (), **more: Any
) -> tuple[World, Creature, Creature]:
    return fight(DeflectAttacks, rolls=rolls, **more)


def test_it_reduces_the_damage_for_the_reaction(strike: Strike) -> None:
    _, hero, foe = deflecting([1])
    # 8 + 7 = 15, less 1 + 3 + 5 = 9, is 6.
    assert strike(foe, hero, [10, 8, 7], weapon=GREAT).damage_dealt == 6
    assert not hero.economy.can_spend(ActionCost.REACTION)
    # Not reduced to 0, so no point of the five.
    assert points(hero) == 5
    # No second Reaction: 2 + 1 = 3.
    assert strike(foe, hero, [10, 2, 1], weapon=GREAT).damage_dealt == 3


def test_a_critical_hit_is_reduced_once(strike: Strike) -> None:
    _, hero, foe = deflecting([2])
    # 8 + 7 + 6 + 5 = 26, less 2 + 3 + 5 = 10, is 16.
    assert strike(foe, hero, [20, 8, 7, 6, 5], weapon=GREAT).damage_dealt == 16


@pytest.mark.parametrize(
    ("rolls", "left"),
    [
        ([1, 12, 4, 6], 47),  # 12 fails against 13: 60 - 4 - 6 - 3
        ([1, 13], 60),
    ],
)
def test_reduced_to_0_it_is_redirected(
    strike: Strike, rolls: list[int], left: int
) -> None:
    _, hero, foe = deflecting(rolls)
    # 8, less 1 + 3 + 5 = 9, is nothing.
    assert strike(foe, hero, [10, 8], weapon=LONGSWORD).damage_dealt == 0
    assert foe.hp == left
    # 5 - 1, whatever the save.
    assert points(hero) == 4


def test_a_reduction_to_exactly_0(strike: Strike) -> None:
    _, hero, foe = deflecting([1, 13])
    # 5 + 4 = 9, less 9.
    strike(foe, hero, [10, 5, 4], weapon=GREAT)
    # 5 - 1.
    assert (hero.hp, points(hero)) == (60, 4)


def test_not_redirected_when_the_policy_says_so(strike: Strike) -> None:
    rows = [Entry(DeflectAttacks.ID, with_=(("redirect", "False"),))]
    _, hero, foe = deflecting([1], entries=rows)
    strike(foe, hero, [10, 8], weapon=LONGSWORD)
    # No point, and no save.
    assert (foe.hp, points(hero)) == (60, 5)


def test_without_a_point_it_reduces_all_the_same(strike: Strike) -> None:
    _, hero, foe = deflecting([1])
    hero.resources.spend("monk.monks_focus", 5)
    # 8 - 9.
    assert strike(foe, hero, [10, 8], weapon=LONGSWORD).damage_dealt == 0
    assert foe.hp == 60


def test_what_it_redirects_is_the_attack_s_type(strike: Strike) -> None:
    _, hero, foe = deflecting([1, 12, 4, 6])
    foe.attach(Resists(foe, DamageType.SLASHING))
    strike(foe, hero, [10, 8], weapon=LONGSWORD)
    # (4 + 6 + 3) // 2 = 6: 60 - 6.
    assert foe.hp == 54


def test_the_total_of_an_attack_of_two_types(strike: Strike) -> None:
    _, hero, foe = deflecting([1])
    foe.attach(Flaming(foe))
    # 7 Slashing and 6 Fire, less 1 + 3 + 5 = 9, is 4.
    assert strike(foe, hero, [10, 7, 6], weapon=LONGSWORD).damage_dealt == 4


def test_of_two_types_the_weapon_s_is_redirected(strike: Strike) -> None:
    _, hero, foe = deflecting([1, 12, 4, 6])
    for source in (Flaming(foe), Immune(foe, DamageType.FIRE)):
        foe.attach(source)
    # 2 Slashing and 6 Fire, less 9, is nothing; 4 + 6 + 3 = 13 Slashing off 60.
    assert strike(foe, hero, [10, 2, 6], weapon=LONGSWORD).damage_dealt == 0
    assert foe.hp == 47


@pytest.mark.parametrize("immune", [False, True])
def test_not_without_damage_of_the_three_types_to_take(
    strike: Strike, immune: bool
) -> None:
    _, hero, foe = deflecting()
    burning = replace(LONGSWORD, damage_type=DamageType.FIRE)
    guard: HookSource = Immune(hero, DamageType.SLASHING)
    if immune:
        hero.attach(guard)
    weapon, dealt = (LONGSWORD, 0) if immune else (burning, 8)
    # None of 8 Slashing, or all of 8 Fire.
    assert strike(foe, hero, [10, 8], weapon=weapon).damage_dealt == dealt
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_a_ranged_attack_is_redirected_up_to_60_feet(strike: Strike) -> None:
    archer = one("Archer", cell=Cell(12, 0))
    world, hero, _ = deflecting([1, 12, 4, 6], foes=[archer])
    shot = strike(archer, hero, [10, 10, 8], weapon=LONGBOW, world=world)
    # 8, less 1 + 3 + 5 = 9.
    assert (shot.outcome, shot.damage_dealt) == (Outcome.HIT, 0)
    # 4 + 6 + 3 = 13 off 60, and 5 - 1.
    assert (archer.hp, points(hero)) == (47, 4)


def test_with_nobody_in_range_no_point_is_expended(strike: Strike) -> None:
    archer = one("Archer", cell=Cell(13, 0))
    world, hero, _ = deflecting([1], foes=[archer])
    shot = strike(archer, hero, [10, 10, 8], weapon=LONGBOW, world=world)
    # 8, less 1 + 3 + 5 = 9.
    assert (shot.outcome, shot.damage_dealt) == (Outcome.HIT, 0)
    # 65 feet off.
    assert (archer.hp, points(hero)) == (60, 5)


def test_a_melee_attack_only_within_5_feet(strike: Strike) -> None:
    far = one("Far", cell=Cell(2, 0), hp=10)
    rows = [Entry(DeflectAttacks.ID, with_=(("target", "lowest_hp of enemies"),))]
    _, hero, foe = deflecting([1], foes=[one("Foe"), far], entries=rows)
    strike(foe, hero, [10, 8], weapon=LONGSWORD)
    # The one chosen is 10 feet off: all 10 left, and no point expended.
    assert (far.hp, points(hero)) == (10, 5)


def test_not_at_one_it_does_not_see(strike: Strike) -> None:
    _, hero, foe = deflecting([1])
    hero.effects.apply(Blinded(hero))
    # The higher of 10 and 2, against a Blinded creature: 8 - 9.
    assert strike(foe, hero, [10, 2, 8], weapon=LONGSWORD).damage_dealt == 0
    # 60, and no point of five.
    assert (foe.hp, points(hero)) == (60, 5)


def test_the_profile() -> None:
    feature = DeflectAttacks(monk(), tables=MONK_TABLES)
    physical = {DamageType.BLUDGEONING, DamageType.PIERCING, DamageType.SLASHING}
    # 1d10 + 3 + 5.
    assert DeflectAttacks.BUFF_PROFILE.of(feature) == Perturbation(
        damage_taken=Reduced(Amount("1d10", 8), frozenset(physical))
    )
