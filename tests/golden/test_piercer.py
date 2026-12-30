"""Piercer (XPHB 206): "Puncture. Once per turn, when you hit a creature with an
attack that deals Piercing damage, you can reroll one of the attack's damage dice,
and you must use the new roll. Enhanced Critical. When you score a Critical Hit that
deals Piercing damage to a creature, you can roll one additional damage die when
determining the extra Piercing damage the target takes."

The hero has Dexterity 16 and level 5: a rapier at +6 for 1d8 + 3 Piercing against
AC 15, so an 8 misses and a 9 hits. The average of a d8 is 4.5: a 4 is rolled again,
and a 5 is not.
"""

from mastery_fixtures import FOES, HERO, at, fighter, seated

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.piercer import Piercer
from dndsim.features.feats.savage_attacker import SavageAttacker
from dndsim.hooks.contexts import HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import DamageType
from golden_harness import Strike
from interaction_fixtures import WEAPON, Flaming
from weapon_fixtures import BLOWGUN, HEAVY_CROSSBOW, LONGSWORD, RAPIER

PIERCER = Piercer.ID


class Thorned(HookSource):
    """1d10 Piercing on each hit."""

    ID = "test.thorned"

    @hook("on_hit")
    def prick(self, ctx: HitContext) -> R:
        ctx.damage.add(dice=Dice(1, 10), damage_type=DamageType.PIERCING)
        return R.APPLIED


class Barbed(HookSource):
    """1d4 Piercing on each hit."""

    ID = "test.barbed"

    @hook("on_hit")
    def prick(self, ctx: HitContext) -> R:
        ctx.damage.add(dice=Dice(1, 4), damage_type=DamageType.PIERCING)
        return R.APPLIED


def fight(
    weapon: Weapon = RAPIER, *, cell: int = 1
) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", weapon, seat=HERO, dexterity=16, strength=16)
    foe = fighter("Foe", cell=cell, hp=100)
    hero.attach(Piercer(hero))
    return seated([hero], [foe]), hero, foe


def test_a_low_die_is_rolled_again_once_a_turn(strike: Strike) -> None:
    world, hero, foe = fight()
    # The 5 stays: 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    # The 4 becomes a 7: 7 + 3 = 10.
    assert strike(hero, foe, [9, 4, 7]).damage_dealt == 10
    # It is spent: 1 + 3 = 4.
    assert strike(hero, foe, [9, 1]).damage_dealt == 4
    # Back on anybody's turn, and the new roll stands: 1 + 3 = 4.
    at(world, 1, FOES)
    assert strike(hero, foe, [9, 2, 1]).damage_dealt == 4


def test_a_miss_spends_nothing(strike: Strike) -> None:
    _, hero, foe = fight()
    # 8 + 6 = 14 misses; then 7 + 3 = 10.
    assert strike(hero, foe, [8]).damage_dealt == 0
    assert strike(hero, foe, [9, 1, 7]).damage_dealt == 10


def test_a_critical_hit_has_one_die_more(strike: Strike) -> None:
    _, hero, foe = fight()
    # 2d8 + 3 and one d8, not doubled: 6 + 7 + 3 = 16, and 5.
    struck = strike(hero, foe, [20, 6, 7, 5])
    assert struck.parts_by_source == {WEAPON: 16, PIERCER: 5}
    # The lowest of the three is the one rolled again, a 2 that becomes an 8:
    # 6 + 7 + 3 = 16, and 8.
    struck = strike(hero, foe, [20, 6, 7, 2, 8])
    assert struck.parts_by_source == {WEAPON: 16, PIERCER: 8}


def test_any_die_of_the_attack_is_rolled_again(strike: Strike) -> None:
    _, hero, foe = fight()
    hero.attach(Flaming(hero))
    # 3 of 8 is 1.5 short of the average, and 1 of 6 is 2.5: the Fire die, now a 6.
    struck = strike(hero, foe, [9, 3, 1, 6])
    # 3 + 3 = 6.
    assert struck.parts_by_source == {WEAPON: 6, "test.flaming": 6}


def test_the_additional_die_is_the_largest_piercing_one(strike: Strike) -> None:
    _, hero, foe = fight(LONGSWORD)
    hero.attach(Thorned(hero))
    # A longsword's 2d8 + 3 are Slashing, so it is a d10 beside the 2d10 Piercing:
    # 5 + 6 + 3 = 14, 7 + 8 = 15, and 9, which no d8 shows.
    struck = strike(hero, foe, [20, 5, 6, 7, 8, 9])
    assert struck.parts_by_source == {WEAPON: 14, "test.thorned": 15, PIERCER: 9}


def test_the_weapon_s_own_dice_count_beside_a_piercing_rider(strike: Strike) -> None:
    world, hero, foe = fight(HEAVY_CROSSBOW, cell=4)
    hero.attach(Flaming(hero))
    hero.attach(Barbed(hero))
    # 2d10 + 3, 2d6 Fire and 2d4 Piercing: the largest Piercing die is the d10.
    # 6 + 7 + 3 = 16, 4 + 5 = 9, 3 + 4 = 7, and 9, which no d4 shows.
    struck = strike(hero, foe, [20, 6, 7, 4, 5, 3, 4, 9], world=world)
    assert struck.parts_by_source == {
        WEAPON: 16,
        "test.flaming": 9,
        "test.barbed": 7,
        PIERCER: 9,
    }


def test_nothing_for_slashing_damage_or_a_weapon_without_a_die(strike: Strike) -> None:
    _, hero, foe = fight(LONGSWORD)
    # 1 + 3 = 4, and 1 + 2 + 3 = 6.
    assert strike(hero, foe, [9, 1]).damage_dealt == 4
    assert strike(hero, foe, [20, 1, 2]).damage_dealt == 6
    world, hero, foe = fight(BLOWGUN, cell=4)
    # A blowgun deals 1 + 3 = 4, on a Critical Hit too.
    assert strike(hero, foe, [20], world=world).damage_dealt == 4


def test_it_rerolls_what_savage_attacker_keeps(strike: Strike) -> None:
    _, hero, foe = fight()
    hero.attach(SavageAttacker(hero))
    # The better of 1 and 3 is the 3, which becomes an 8: 8 + 3 = 11.
    assert strike(hero, foe, [9, 1, 3, 8]).damage_dealt == 11
