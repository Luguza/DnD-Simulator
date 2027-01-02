"""Flurry of Blows (XPHB 101): "You can expend 1 Focus Point to make two Unarmed Strikes
as a Bonus Action."

The Monk of `monk_fixtures.py`, without Martial Arts: +3 by Strength, so a 12 hits AC
15, for 1 + 0; a DC of 8 + 0 + 3 = 11, which a foe's d20 alone is held to; and five
Focus Points.
"""

from dndsim.apl.apl import Entry
from dndsim.conditions.charmed import Charmed
from dndsim.core.geometry import Cell
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.martial_arts_die import MartialArtsDie
from dndsim.features.classes.monk.stunning_strike import StunningStrike
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, Condition
from monk_fixtures import fight, monk, one, points, take
from weapon_fixtures import LEATHER_ARMOR, LONGSWORD

FLURRY = FlurryOfBlows.ID
BEHIND = Cell(-1, 0)


def test_two_strikes_for_a_point_and_the_bonus_action() -> None:
    world, hero, foe = fight(FlurryOfBlows)
    assert take(world, hero, FLURRY, [12, 12])
    # 60 - 1 - 1, and 5 - 1.
    assert (foe.hp, points(hero)) == (58, 4)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert not take(world, hero, FLURRY)


def test_a_miss_and_a_critical_hit_with_the_die() -> None:
    world, hero, foe = fight(MartialArtsDie, FlurryOfBlows)
    take(world, hero, FLURRY, [11, 20, 5, 7])
    # 11 + 3 = 14 misses; 2d8 is 5 + 7: 60 - 12.
    assert foe.hp == 48


def test_it_asks_for_neither_monk_weapons_nor_no_armor() -> None:
    clad = monk(armour=LEATHER_ARMOR, weapon=LONGSWORD)
    world, hero, foe = fight(FlurryOfBlows, hero=clad)
    assert take(world, hero, FLURRY, [12, 12])
    # 60 - 1 - 1.
    assert foe.hp == 58


def test_each_strike_at_another_target() -> None:
    other = one("Other", cell=BEHIND, hp=50)
    world, hero, foe = fight(FlurryOfBlows, foes=[one("Foe"), other])
    take(world, hero, FLURRY, [12, 12], second_target="lowest_hp of enemies")
    # 60 - 1 and 50 - 1.
    assert (foe.hp, other.hp) == (59, 49)


def test_each_strike_of_another_option() -> None:
    world, hero, foe = fight(FlurryOfBlows)
    # 10 fails against 11; then the better of 2 and 12 hits one that is Prone.
    take(world, hero, FLURRY, [10, 2, 12], option="shove_prone")
    assert foe.has_condition(Condition.PRONE)
    # 60 - 1.
    assert foe.hp == 59


def test_the_second_finds_another_when_the_first_kills() -> None:
    other = one("Other", cell=BEHIND)
    world, hero, foe = fight(FlurryOfBlows, foes=[one("Foe", hp=1), other])
    first = "lowest_hp of enemies"
    take(world, hero, FLURRY, [12, 12], target=first, second_target=first)
    # 1 - 1 and 60 - 1.
    assert (foe.hp, other.hp) == (0, 59)


def test_the_second_finds_nobody() -> None:
    world, hero, foe = fight(FlurryOfBlows)
    # 10 fails against 11 and is out of reach; no second d20 is rolled.
    take(world, hero, FLURRY, [10], option="shove_push")
    assert foe.position == Cell(2, 0)
    # 5 - 1.
    assert (foe.hp, points(hero)) == (60, 4)


def test_a_strike_it_may_not_make_goes_to_another() -> None:
    charmer, other = one("Charmer"), one("Other", cell=BEHIND)
    world, hero, _ = fight(FlurryOfBlows, foes=[charmer, other])
    hero.effects.apply(Charmed(hero, caster=charmer))
    take(world, hero, FLURRY, [12, 12])
    # A Charmed creature can't attack its charmer: 60, and 60 - 1 - 1.
    assert (charmer.hp, other.hp) == (60, 58)


def test_no_flurry_without_a_point() -> None:
    world, hero, _ = fight(FlurryOfBlows)
    hero.resources.spend("monk.monks_focus", 5)
    assert not take(world, hero, FLURRY)


def test_a_policy_reads_each_strike_as_the_attack_it_is() -> None:
    rows = [Entry(StunningStrike.ID, "trigger.crit")]
    # The foe's save against the Critical Hit's 8 + 2 + 3 = 13.
    world, hero, foe = fight(FlurryOfBlows, StunningStrike, entries=rows, rolls=[12])
    take(world, hero, FLURRY, [12, 20])
    # 5 - 1 for the Flurry - 1 for the Critical Hit, and none for the first hit.
    assert points(hero) == 3
    assert foe.has_condition(Condition.STUNNED)


def test_the_profile() -> None:
    _, hero, _ = fight()
    # Two attacks more.
    assert FlurryOfBlows.BUFF_PROFILE.of(FlurryOfBlows(hero)) == Perturbation(
        extra_attacks=2
    )
