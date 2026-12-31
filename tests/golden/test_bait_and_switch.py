"""Bait and Switch (XPHB 94): "When you're within 5 feet of a creature on your turn, you
can expend one Superiority Die and switch places with that creature, provided you spend
at least 5 feet of movement and the creature is willing and doesn't have the
Incapacitated condition. This movement doesn't provoke Opportunity Attacks. Roll the
Superiority Die. Until the start of your next turn, you or the other creature (your
choice) gains a bonus to AC equal to the number rolled."

The Battle Master is at 0 with AC 15, Speed 30 and four d8s, its ally at -1 with AC 15,
and the foe at 1 with a longsword at +3 for 1d8, so a 12 hits AC 15.
"""

import pytest
from battle_master_fixtures import dice, fight, one, take
from mastery_fixtures import HERO, LATER, at

from dndsim.conditions.frightened import Frightened
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.prone import Prone
from dndsim.conditions.restrained import Restrained
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.bait_and_switch import BaitAndSwitch
from dndsim.features.classes.fighter.battle_master.evasive_footwork import (
    EvasiveFootwork,
)
from dndsim.features.classes.fighter.battle_master.lunging import Lunging
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount, LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost, Outcome, Size
from golden_harness import Strike
from weapon_fixtures import LONGSWORD


class Vigilant(HookSource):
    """Fails the test when somebody may be attacked for leaving its reach."""

    __slots__ = ()

    ID = "test.vigilant"

    @hook("on_leave_reach")
    def leaves(self, ctx: LeaveReachContext) -> R:
        raise AssertionError(f"{ctx.mover} provoked")


def beside(
    ally_at: tuple[int, int] = (-1, 0), *, size: Size = Size.MEDIUM, foe_at: int = 1
) -> tuple[World, Creature, Creature, Creature]:
    ally = one("Ally", seat=LATER, size=size)
    ally.position = Cell(*ally_at)
    foe = one("Foe", cell=foe_at, weapon=LONGSWORD)
    world, hero, foe = fight(BaitAndSwitch, foes=[foe], allies=[ally])
    return world, hero, ally, foe


def places(*creatures: Creature) -> list[Cell]:
    return [each.position for each in creatures]


@pytest.mark.parametrize("ally_at", [(-1, 0), (-1, -1)])
def test_they_switch_places_for_a_die_and_5_feet(ally_at: tuple[int, int]) -> None:
    world, hero, ally, foe = beside(ally_at)
    foe.attach(Vigilant(foe))
    assert take(world, hero, BaitAndSwitch, rolls=[4])
    assert places(hero, ally) == [Cell(*ally_at), Cell(0, 0)]
    assert dice(hero) == 3
    # 30 - 5 = 25, and no action.
    assert hero.economy.movement_ft == 25
    assert ally.economy.can_spend(ActionCost.REACTION)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)


@pytest.mark.parametrize(("gains", "bonus"), [("you", (4, 0)), ("other", (0, 4))])
def test_one_of_them_gains_the_number_rolled(
    strike: Strike, gains: str, bonus: tuple[int, int]
) -> None:
    world, hero, ally, foe = beside()
    assert take(world, hero, BaitAndSwitch, rolls=[4], gains=gains)
    foe.position = Cell(0, 1)
    for creature, more in zip((hero, ally), bonus, strict=True):
        if not more:
            # 12 + 3 = 15 hits.
            assert strike(foe, creature, [12, 1]).outcome is Outcome.HIT
            continue
        # 15 + 4 = 19: 15 + 3 = 18 misses and 16 + 3 = 19 hits, also after the turn.
        at(world, 1, HERO, TurnPhase.END)
        assert strike(foe, creature, [15]).outcome is Outcome.MISS
        assert strike(foe, creature, [16, 1]).outcome is Outcome.HIT
    # Until the start of the next turn.
    at(world, 2, HERO)
    for creature in (hero, ally):
        assert strike(foe, creature, [12, 1]).outcome is Outcome.HIT


def test_it_adds_to_evasive_footwork(strike: Strike) -> None:
    ally = one("Ally", cell=-1, seat=LATER)
    foe = one("Foe", weapon=LONGSWORD)
    maneuvers = (BaitAndSwitch, EvasiveFootwork)
    world, hero, foe = fight(*maneuvers, foes=[foe], allies=[ally])
    assert take(world, hero, BaitAndSwitch, rolls=[2])
    assert take(world, hero, EvasiveFootwork, rolls=[3])
    foe.position = Cell(0, 1)
    # 15 + 2 + 3 = 20: 16 + 3 = 19 misses and 17 + 3 = 20 hits.
    assert strike(foe, hero, [16]).outcome is Outcome.MISS
    assert strike(foe, hero, [17, 1]).outcome is Outcome.HIT


def test_once_a_turn() -> None:
    world, hero, ally, _ = beside()
    assert take(world, hero, BaitAndSwitch, rolls=[4])
    assert not take(world, hero, BaitAndSwitch)
    assert dice(hero) == 3
    at(world, 2, HERO)
    hero.economy.turn_started(30)
    assert take(world, hero, BaitAndSwitch, rolls=[4])
    # Back again.
    assert places(hero, ally) == [Cell(0, 0), Cell(-1, 0)]


def test_not_with_a_foe_nor_an_ally_10_feet_away() -> None:
    # The foe is beside it and the ally two squares off: all four dice are left.
    world, hero, ally, _ = beside((-2, 0))
    assert not take(world, hero, BaitAndSwitch)
    assert dice(hero) == 4


def test_nothing_is_spent_on_one_the_policy_names_too_far_away() -> None:
    world, hero, ally, _ = beside()
    far = one("Far", cell=-5, seat=LATER)
    world.seat(far, "heroes")
    assert take(world, hero, BaitAndSwitch, creature="farthest of allies")
    assert places(hero, ally, far) == [Cell(0, 0), Cell(-1, 0), Cell(-5, 0)]
    assert (dice(hero), hero.economy.movement_ft) == (4, 30)
    # Or the policy would ask for it without end.
    assert not take(world, hero, BaitAndSwitch)


def test_the_ally_must_not_be_incapacitated() -> None:
    world, hero, ally, _ = beside()
    ally.effects.apply(Incapacitated(ally))
    assert not take(world, hero, BaitAndSwitch)


def test_it_takes_5_feet_of_movement() -> None:
    world, hero, _, _ = beside()
    hero.economy.move(30)
    assert not take(world, hero, BaitAndSwitch)


def test_not_at_speed_0() -> None:
    world, hero, _, foe = beside()
    hero.effects.apply(Restrained(hero, caster=foe))
    assert not take(world, hero, BaitAndSwitch)


def test_crawling_costs_an_extra_foot_for_each() -> None:
    world, hero, _, _ = beside()
    hero.effects.apply(Prone(hero))
    assert take(world, hero, BaitAndSwitch, rolls=[4])
    # 30 - 10.
    assert hero.economy.movement_ft == 20


def test_not_closer_to_what_either_fears() -> None:
    world, hero, ally, foe = beside(foe_at=2)
    hero.effects.apply(Frightened(hero, caster=foe))
    # The hero goes from 10 to 15 feet from it.
    assert take(world, hero, BaitAndSwitch, rolls=[4])
    at(world, 2, HERO)
    hero.economy.turn_started(30)
    # And would come back from 15 to 10.
    assert not take(world, hero, BaitAndSwitch)


def test_a_larger_ally_must_fit_where_the_other_stood() -> None:
    # A Large ally on (-2, 0) to (-1, 1): it would fill (0, 0) to (1, 1), where the
    # foe at 1 stands; and beside a foe at 2, nobody's.
    world, hero, ally, _ = beside((-2, 0), size=Size.LARGE)
    assert not take(world, hero, BaitAndSwitch)
    world, hero, ally, _ = beside((-2, 0), size=Size.LARGE, foe_at=2)
    assert take(world, hero, BaitAndSwitch, rolls=[4])
    assert places(hero, ally) == [Cell(-2, 0), Cell(0, 0)]


def test_a_larger_ally_must_not_fill_the_hero_s_new_place() -> None:
    # On (1, 0) to (2, 1), it would fill (0, 0) to (1, 1), and the hero goes to
    # (1, 0).
    world, hero, _, _ = beside((1, 0), size=Size.LARGE, foe_at=5)
    assert not take(world, hero, BaitAndSwitch)


def test_it_is_a_move_of_the_hero_s() -> None:
    world, hero, _, _ = beside()
    lunging = Lunging(hero)
    hero.effects.apply(lunging)
    assert take(world, hero, BaitAndSwitch, rolls=[4])
    assert lunging.moved


def test_not_without_a_die() -> None:
    world, hero, _, _ = beside()
    for round_number in (2, 3, 4, 5):
        assert take(world, hero, BaitAndSwitch, rolls=[1])
        at(world, round_number, HERO)
        hero.economy.turn_started(30)
    assert not take(world, hero, BaitAndSwitch)


def test_the_profile() -> None:
    # Level 5's d8, on one of the two within 5 feet.
    _, hero, _, _ = beside()
    assert BaitAndSwitch.BUFF_PROFILE is not None
    assert BaitAndSwitch.BUFF_PROFILE.of(BaitAndSwitch(hero)) == Perturbation(
        target_ac=Amount(Dice(1, 8)),
        targets="allies.within(5)",
        max_targets=1,
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
