"""Telekinetic Movement (XPHB 98): "As a Magic action, choose one target you can see
within 30 feet of yourself; the target must be a loose object that is Large or smaller
or one willing creature other than you. You transport the target up to 30 feet to an
unoccupied space you can see. [...] Once you take this action, you can't do so again
until you finish a Short or Long Rest unless you expend a Psionic Energy Die (no action
required) to restore your use of it."

The Psi Warrior is level 5, with six dice, at 0; the foe is 5 feet from it and its ally
10, all on one line.
"""

import pytest
from mastery_fixtures import LATER
from psi_fixtures import bind, dice, one, psi, seated, take

from dndsim.conditions.invisible import Invisible
from dndsim.conditions.restrained import Restrained
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.psi_warrior.psionic_power import (
    ENERGY,
    PsionicPower,
)
from dndsim.features.classes.fighter.psi_warrior.telekinetic_movement import (
    TelekineticMovement,
)
from dndsim.features.classes.fighter.psi_warrior.transport import RestoreTransport
from dndsim.rules.enums import ActionCost, RecoveryTrigger
from weapon_fixtures import LONGSWORD

MOVE, RESTORE = TelekineticMovement.ID, RestoreTransport.ID


def fight(
    ally_at: int = 2, foe_at: int = 1, *, powered: bool = True
) -> tuple[World, Creature, Creature, Creature]:
    hero = psi()
    ally = one("Ally", cell=ally_at, seat=LATER)
    foe = one("Foe", cell=foe_at, strength=16, weapon=LONGSWORD)
    world = seated([hero, ally], [foe])
    features = (PsionicPower, TelekineticMovement)
    bind(hero, world, *features[not powered :], entries=[])
    return world, hero, ally, foe


def moves(world: World, hero: Creature, **chosen: str) -> bool:
    return take(world, hero, TelekineticMovement, MOVE, **chosen)


def restores(world: World, hero: Creature) -> bool:
    return take(world, hero, TelekineticMovement, RESTORE)


def test_an_ally_goes_30_feet_away_from_a_foe() -> None:
    world, hero, ally, foe = fight()
    assert moves(world, hero)
    # 6 squares on from 2. The foe beside it has its Reaction still.
    assert ally.position == Cell(8, 0)
    assert foe.economy.can_spend(ActionCost.REACTION)
    # A Magic action, and nothing of the ally's.
    assert not hero.economy.can_spend(ActionCost.ACTION)
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert ally.economy.can_spend(ActionCost.REACTION)
    assert dice(hero) == 6


def test_or_toward_one_and_no_farther_than_beside_it() -> None:
    world, hero, ally, _ = fight(ally_at=-3, foe_at=3)
    ally.position = Cell(-3, 1)
    assert moves(world, hero, way="toward")
    # 5 squares of the 6 take it from -3 to 2, 5 feet from the foe at 3.
    assert ally.position.x == 2


@pytest.mark.parametrize(
    ("feet", "ends"),
    # 30 feet at most, 6 squares on from 2; and 15 when no more is asked for, 3.
    [("45", 8), ("15", 5)],
)
def test_up_to_30_feet(feet: str, ends: int) -> None:
    world, hero, ally, _ = fight()
    moves(world, hero, feet=feet)
    assert ally.position == Cell(ends, 0)


def test_neither_speed_0_nor_0_hit_points_stops_it() -> None:
    world, hero, ally, foe = fight()
    ally.effects.apply(Restrained(ally, caster=foe))
    assert moves(world, hero)
    assert ally.position == Cell(8, 0)
    world, hero, ally, _ = fight()
    ally.player_character = True
    ally.hp = 0
    # From 2, 6 squares.
    assert moves(world, hero, creatures="allies.down")
    assert ally.position == Cell(8, 0)


def test_one_creature_and_only_a_willing_one() -> None:
    world, hero, ally, foe = fight()
    other = one("Other", cell=-1, seat=LATER)
    world.seat(other, "heroes")
    moves(world, hero)
    assert (ally.position, other.position) == (Cell(8, 0), Cell(-1, 0))
    # A foe is not willing: nobody is moved.
    world, hero, ally, foe = fight()
    moves(world, hero, creatures="enemies", of="nearest of allies")
    assert (ally.position, foe.position) == (Cell(2, 0), Cell(1, 0))


@pytest.mark.parametrize(("cell", "could"), [(6, True), (7, False)])
def test_within_30_feet(cell: int, could: bool) -> None:
    # 6 squares are 30 feet; 7 are 35, and with nobody to move it is not offered.
    world, hero, _, _ = fight(ally_at=cell)
    assert moves(world, hero) is could


def test_not_one_it_cannot_see() -> None:
    world, hero, ally, _ = fight()
    ally.effects.apply(Invisible(ally))
    assert not moves(world, hero)


def test_it_stops_short_of_a_creature_in_the_way() -> None:
    world, hero, ally, _ = fight()
    world.seat(one("Wall", cell=5), "foes")
    # 2, 3, 4, and 5 is occupied.
    moves(world, hero)
    assert ally.position == Cell(4, 0)


def test_one_use_and_a_die_restores_it() -> None:
    world, hero, _, _ = fight()
    # Nothing to restore yet.
    assert not restores(world, hero)
    assert moves(world, hero, feet="5")
    assert not moves(world, hero)
    assert restores(world, hero)
    # No action required, and one die of the 6.
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert dice(hero) == 5
    assert not restores(world, hero)
    assert moves(world, hero, feet="5")
    hero.resources.spend(ENERGY, 5)
    assert not restores(world, hero)


@pytest.mark.parametrize(
    "rest", [RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST]
)
def test_a_rest_gives_the_use_back(rest: RecoveryTrigger) -> None:
    world, hero, _, _ = fight(powered=False)
    assert moves(world, hero, feet="5")
    # With no dice at all, neither at once nor for one.
    assert not moves(world, hero)
    assert not restores(world, hero)
    hero.resources.recover(rest)
    assert moves(world, hero)
