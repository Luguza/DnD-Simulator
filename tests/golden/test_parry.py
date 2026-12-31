"""Parry (XPHB 95): "When another creature damages you with a melee attack roll, you can
take a Reaction and expend one Superiority Die to reduce the damage by the number you
roll on your Superiority Die plus your Strength or Dexterity modifier (your choice)."

The Battle Master has AC 15, 60 hit points, Strength 16 (+3) and four d8s, which are the
world's dice. The foe has Strength 20 (+5) and is level 5 (+3): a longsword at +8 for
1d8 + 5.
"""

from collections.abc import Iterable

import pytest
from battle_master_fixtures import battle_master, dice, fight, one

from dndsim.apl.apl import Entry
from dndsim.core.dice import Dice
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.damage import resolve_damage
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    SUPERIORITY,
)
from dndsim.features.classes.fighter.battle_master.parry import Parry
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount, MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost, DamageType
from golden_harness import Strike
from interaction_fixtures import Immune
from weapon_fixtures import HANDAXE, LONGSWORD


class Grazing(HookSource):
    """5 damage on a miss."""

    __slots__ = ()

    ID = "test.grazing"

    @hook("on_miss")
    def graze(self, ctx: MissContext) -> R:
        ctx.damage.add(flat=5)
        return R.APPLIED


def parrying(
    *rolls: int,
    weapon: Weapon = LONGSWORD,
    cell: int = 1,
    hero: Creature | None = None,
    entries: Iterable[Entry] | None = None,
) -> tuple[World, Creature, Creature]:
    foe = one("Foe", cell=cell, scores={Ability.STRENGTH: 20}, weapon=weapon)
    return fight(Parry, rolls=rolls, hero=hero, foes=[foe], entries=entries)


def test_the_die_and_the_modifier_come_off_the_damage(strike: Strike) -> None:
    world, hero, foe = parrying(2)
    # 7 + 8 = 15 hits for 6 + 5 = 11, less 2 + 3 = 5: 6 of the 60.
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == 6
    assert dice(hero) == 3
    assert not hero.economy.can_spend(ActionCost.REACTION)
    # One Reaction: the next 11 is whole.
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == 11
    assert dice(hero) == 3


def test_no_more_than_the_damage(strike: Strike) -> None:
    world, hero, foe = parrying(8)
    # 1 + 5 = 6, less 8 + 3 = 11.
    assert strike(foe, hero, [7, 1], world=world).damage_dealt == 0
    assert hero.hp == 60


def test_the_better_of_the_two_modifiers(strike: Strike) -> None:
    nimble = battle_master(strength=8, dexterity=18)
    world, hero, foe = parrying(2, hero=nimble)
    # 11, less 2 + 4 = 6.
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == 5


def test_a_roll_of_1_and_a_modifier_of_minus_1(strike: Strike) -> None:
    weak = battle_master(strength=8, dexterity=8)
    world, hero, foe = parrying(1, hero=weak)
    # 11, less 1 - 1 = 0; the die is rolled all the same.
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == 11
    assert dice(hero) == 3


def test_a_critical_hit_is_reduced_by_one_die(strike: Strike) -> None:
    world, hero, foe = parrying(2)
    # 6 + 6 + 5 = 17, less 2 + 3 = 5.
    assert strike(foe, hero, [20, 6, 6], world=world).damage_dealt == 12


def test_not_a_thrown_weapon_s(strike: Strike) -> None:
    world, hero, foe = parrying(weapon=HANDAXE, cell=3)
    # Thrown over 15 feet: 4 + 5 = 9.
    assert strike(foe, hero, [7, 4], world=world).damage_dealt == 9
    assert dice(hero) == 4


def test_what_a_miss_deals_is_dealt_with_the_attack_roll_too(strike: Strike) -> None:
    world, hero, foe = parrying(1)
    foe.attach(Grazing(foe))
    # 6 + 8 = 14 misses; 5, less 1 + 3 = 4.
    assert strike(foe, hero, [6], world=world).damage_dealt == 1
    assert dice(hero) == 3


def test_not_damage_that_no_attack_roll_deals() -> None:
    # All 7 of the 60: 53, and four dice.
    _, hero, foe = parrying()
    fire = resolve_damage(hero, {DamageType.FIRE: 7}, rng=ScriptedRng([]), attacker=foe)
    assert (fire, hero.hp) == (7, 53)
    assert dice(hero) == 4


def test_not_against_damage_it_is_immune_to(strike: Strike) -> None:
    # 11 Slashing, of which it takes none: all four dice are left.
    world, hero, foe = parrying()
    hero.attach(Immune(hero, DamageType.SLASHING))
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == 0
    assert dice(hero) == 4
    assert hero.economy.can_spend(ActionCost.REACTION)


@pytest.mark.parametrize(
    ("least", "dealt", "left"),
    # Of 11: worth a die at 11, for 11 - 5 = 6, and not at 12.
    [("11", 6, 3), ("12", 11, 4)],
)
def test_the_least_damage_worth_a_die_is_the_policy_s(
    strike: Strike, least: str, dealt: int, left: int
) -> None:
    entries = [Entry(Parry.ID, with_=(("least", least),))]
    world, hero, foe = parrying(2, entries=entries)
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == dealt
    assert dice(hero) == left


def test_not_when_the_policy_declines(strike: Strike) -> None:
    # 6 + 5 = 11, whole, and four dice.
    world, hero, foe = parrying(entries=[])
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == 11
    assert dice(hero) == 4


def test_not_without_a_die(strike: Strike) -> None:
    # 6 + 5 = 11, whole.
    world, hero, foe = parrying()
    hero.resources.spend(SUPERIORITY, 4)
    assert strike(foe, hero, [7, 6], world=world).damage_dealt == 11
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_the_profile() -> None:
    _, hero, _ = parrying()
    assert Parry.BUFF_PROFILE is not None
    # A d8 and Strength's 3.
    assert Parry.BUFF_PROFILE.of(Parry(hero)) == Perturbation(
        damage_taken=Reduced(Amount(Dice(1, 8), 3))
    )
