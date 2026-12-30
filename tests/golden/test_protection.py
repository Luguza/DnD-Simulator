"""Protection (XPHB 209): "When a creature you can see attacks a target other than
you that is within 5 feet of you, you can take a Reaction to interpose your Shield if
you're holding one. You impose Disadvantage on the triggering attack roll and all
other attack rolls against the target until the start of your next turn if you remain
within 5 feet of the target."

The foe has Strength 16 and a longsword: +6 against AC 15, so an 8 misses and a 9
hits, for 1d8 + 3. Two d20s in a script are a roll with Disadvantage, the lower
counting. It stands within 5 feet of the guard and of the guard's ally, who are side
by side.
"""

from typing import Any

import pytest
from mastery_fixtures import FOES, HERO, LATER, at, fighter, give, seated

from dndsim.conditions.invisible import Invisible
from dndsim.core.geometry import Cell
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.forced_movement import teleport
from dndsim.engine.world import World
from dndsim.features.feats.protection import Protection
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, Outcome
from golden_harness import Strike
from weapon_fixtures import LONGSWORD


def fight(
    *, shield: bool = True, declines: bool = False, cell: int = 0
) -> tuple[World, Creature, Creature, Creature]:
    """The guard, its ally and the foe, on the foe's turn."""
    guard = fighter("Guard", seat=HERO, cell=cell)
    guard.shield = shield
    ally = fighter("Ally", seat=LATER, cell=1)
    foe = fighter("Foe", LONGSWORD, strength=16)
    foe.position = Cell(1, 1)
    world = seated([guard, ally], [foe])
    give(guard, world, Protection, declines=declines)
    at(world, 1, FOES)
    return world, guard, ally, foe


def test_the_attack_and_every_later_one_have_disadvantage(strike: Strike) -> None:
    world, guard, ally, foe = fight()
    assert strike(foe, ally, [20, 8]).outcome is Outcome.MISS
    assert not guard.economy.can_spend(ActionCost.REACTION)
    # 9 + 6 = 15 hits, for 5 + 3 = 8.
    assert strike(foe, ally, [20, 9, 5]).damage_dealt == 8
    # Whoever makes it.
    other = fighter("Other", LONGSWORD, strength=16)
    other.position = Cell(2, 0)
    world.seat(other, "foes")
    assert strike(other, ally, [20, 8]).outcome is Outcome.MISS


def test_it_ends_as_the_guard_s_next_turn_starts(strike: Strike) -> None:
    world, guard, ally, foe = fight()
    strike(foe, ally, [20, 8])
    at(world, 1, LATER)
    assert strike(foe, ally, [20, 8]).outcome is Outcome.MISS
    at(world, 2, HERO)
    # Its Reaction is still spent, so nothing starts it again.
    assert not guard.economy.can_spend(ActionCost.REACTION)
    assert strike(foe, ally, [9, 5]).outcome is Outcome.HIT


@pytest.mark.parametrize("mover", ["Guard", "Ally"])
def test_it_ends_once_they_are_apart(strike: Strike, mover: str) -> None:
    world, guard, ally, foe = fight()
    strike(foe, ally, [20, 8])
    one = {"Guard": guard, "Ally": ally}[mover]
    home = one.position
    # 10 feet from the other, and the ally still beside the foe.
    away = {"Guard": Cell(-1, 0), "Ally": Cell(2, 0)}[mover]
    teleport(world, one, away)
    assert guard.distance_to(ally) == 10
    assert strike(foe, ally, [9, 5]).outcome is Outcome.HIT
    # Back is not to have remained.
    teleport(world, one, home)
    assert strike(foe, ally, [9, 5]).outcome is Outcome.HIT


@pytest.mark.parametrize("case", [{"shield": False}, {"declines": True}, {"cell": -1}])
def test_nothing_with_no_shield_not_wanted_or_10_feet_away(
    strike: Strike, case: dict[str, Any]
) -> None:
    _, guard, ally, foe = fight(**case)
    # One d20: 9 + 6 = 15 hits, for 5 + 3 = 8.
    assert strike(foe, ally, [9, 5]).damage_dealt == 8
    assert guard.economy.can_spend(ActionCost.REACTION)


def test_nothing_on_an_attack_on_the_guard(strike: Strike) -> None:
    _, guard, _, foe = fight()
    # The guard's Shield makes AC 17: 11 + 6 = 17 hits on one d20, for 5 + 3 = 8.
    assert strike(foe, guard, [11, 5]).damage_dealt == 8
    assert guard.economy.can_spend(ActionCost.REACTION)


def test_nothing_against_a_foe_it_cannot_see(strike: Strike) -> None:
    _, guard, ally, foe = fight()
    foe.effects.apply(Invisible(foe))
    # Advantage alone, the higher counting: 9 + 6 = 15 hits, for 5 + 3 = 8.
    assert strike(foe, ally, [2, 9, 5]).damage_dealt == 8
    assert guard.economy.can_spend(ActionCost.REACTION)


def test_the_profile() -> None:
    _, guard, _, _ = fight()
    # One ally within 5 feet, until the guard's next turn.
    assert Protection.BUFF_PROFILE.of(Protection(guard)) == Perturbation(
        their_disadvantage=True,
        targets="allies.within(5)",
        max_targets=1,
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
