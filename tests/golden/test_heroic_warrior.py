"""Heroic Warrior (XPHB 96): "During combat, you can give yourself Heroic Inspiration
whenever you start your turn without it." Expended, it is a die rolled again (XPHB 368):
"you can expend it to reroll any die immediately after rolling it, and you must use the
new roll."

The Champion is level 10 with Strength 16: a greatsword at +7 for 2d6 + 3 against AC 15,
so a 7 misses and an 8 hits.
"""

from gate_fixtures import arm, hero_of, turn
from mastery_fixtures import FOES, seated

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.champion.heroic_warrior import HeroicWarrior
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.rules.enums import ActionCost, Outcome
from golden_harness import Strike
from interaction_fixtures import dummy
from weapon_fixtures import GREATSWORD


def fight() -> tuple[World, Creature, Creature]:
    hero, foe = hero_of(10, strength=16, weapon=GREATSWORD), dummy()
    foe.initiative = FOES
    world = seated([hero], [foe])
    arm(hero, world, [Entry("heroic_inspiration.attack")], HeroicWarrior)
    return world, hero, foe


def test_one_reroll_from_each_turn_s_start(strike: Strike) -> None:
    world, hero, foe = fight()
    # None before its first turn: 7 + 7 = 14 misses.
    assert strike(hero, foe, [7]).outcome is Outcome.MISS

    def attack() -> None:
        # The 7 is rolled again: 8 + 7 = 15 hits for 4 + 5 + 3 = 12. The next 7
        # stands.
        assert strike(hero, foe, [7, 8, 4, 5]).damage_dealt == 12
        assert strike(hero, foe, [7]).outcome is Outcome.MISS

    turn(world, hero, 1, attack)
    # Nor does the foe's turn give one.
    turn(world, foe, 1, lambda: None)
    assert strike(hero, foe, [7]).outcome is Outcome.MISS
    turn(world, hero, 2, attack)


def test_one_kept_is_not_two(strike: Strike) -> None:
    world, hero, foe = fight()
    # Two turns that expend none: 5 + 6 + 3 = 14 with the first 7 rolled again, and
    # the second 7 stands.
    turn(world, hero, 1, lambda: None)
    turn(world, foe, 1, lambda: None)
    turn(world, hero, 2, lambda: None)
    assert strike(hero, foe, [7, 8, 5, 6]).damage_dealt == 14
    assert strike(hero, foe, [7]).outcome is Outcome.MISS


def test_it_costs_nothing() -> None:
    world, hero, _ = fight()
    left: list[bool] = []

    def look() -> None:
        # The turn's Action, Bonus Action and Reaction.
        left.extend(hero.economy.can_spend(cost) for cost in ActionCost)

    turn(world, hero, 1, look)
    assert left == [True, True, True]


def test_what_it_may_be_expended_on_is_the_policy_s() -> None:
    # One id for each kind of roll.
    assert HeroicWarrior.provides() == HeroicInspiration.gates()
    assert HeroicInspiration.gates() == {
        "heroic_inspiration.attack",
        "heroic_inspiration.save",
        "heroic_inspiration.check",
        "heroic_inspiration.initiative",
        "heroic_inspiration.damage",
    }
