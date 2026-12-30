"""Branches of the Tree (XPHB 56): "Whenever a creature you can see starts its turn
within 30 feet of you while your Rage is active, you can take a Reaction to summon
spectral branches of the World Tree around it. The target must succeed on a Strength
saving throw (DC 8 plus your Strength modifier and Proficiency Bonus) or be teleported
to an unoccupied space you can see within 5 feet of yourself or in the nearest
unoccupied space you can see. After the target teleports, you can reduce its Speed to 0
until the end of the current turn."

The Barbarian is level 6 with Strength 16: DC 8 + 3 + 3 = 14, and it is in its Rage.
The foe has Strength 10, so its save is the d20 alone, and a Speed of 30 feet; it
stands 20 feet away unless told otherwise.
"""

from collections.abc import Sequence
from typing import Any

import pytest
from mastery_fixtures import FOES, HERO, LATER, at

from dndsim.actions.base import Action
from dndsim.apl.apl import Apl, Entry
from dndsim.conditions.invisible import Invisible
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.world_tree.branches_of_the_tree import (
    BranchesOfTheTree,
)
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, ActionCost
from interaction_fixtures import TABLES, creature


class Watch:
    """Takes nothing, and notes the movement a turn begins with."""

    feet = -1

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        self.feet = actor.economy.movement_ft


def fight(
    *saves: int, cell: int = 4, raging: bool = True, **chosen: str
) -> tuple[World, Creature, Creature]:
    """The Barbarian and the foe, the round's first turn over. `saves` are the
    foe's d20s."""
    hero = creature("Hero", strength=16, level=6, ac=None)
    hero.initiative = HERO
    foe = other("Foe", cell)
    world = World(rng=ScriptedRng(saves))
    world.seat(hero, "heroes")
    world.seat(foe, "foes")
    at(world, 1, HERO)
    rage = Rage(hero, tables=TABLES)
    hero.attach(rage)
    hero.attach(BranchesOfTheTree(hero, tables=TABLES))
    entry = Entry(BranchesOfTheTree.ID, with_=tuple(chosen.items()))
    policy = Apl(
        [entry],
        actions=[BranchesOfTheTree.ID],
        params={BranchesOfTheTree.ID: BranchesOfTheTree.PARAMS},
    )
    hero.dispatcher.bind(gate=policy.bind(hero, world))
    hero.economy.turn_started(hero.speed_ft)
    if raging:
        rage.enter().execute(rng=ScriptedRng([]))
    return world, hero, foe


def other(name: str, cell: int, seat: InitiativeKey = FOES) -> Creature:
    one = creature(name, cell=cell)
    one.initiative = seat
    return one


def turn(world: World, one: Creature, number: int = 1) -> int:
    """Run a turn in which `one` does nothing, and return the movement it had."""
    watch = Watch()
    take_turn(world, one, number, policy=watch, rng=ScriptedRng([]))
    return watch.feet


def ready(hero: Creature) -> bool:
    return hero.economy.can_spend(ActionCost.REACTION)


def test_a_failed_save_brings_the_foe_over_and_holds_it() -> None:
    world, hero, foe = fight(13)
    # 13 < 14 fails: beside the Barbarian, with no movement this turn.
    assert turn(world, foe) == 0
    assert hero.distance_to(foe) == 5
    assert not ready(hero)
    # "until the end of the current turn", which is over.
    assert foe.speed_ft == 30


def test_a_save_leaves_the_foe_and_spends_the_reaction() -> None:
    world, hero, foe = fight(14)
    # 14 meets the DC: 20 feet away still, with all 30 feet.
    assert turn(world, foe) == 30
    assert foe.position == Cell(4, 0)
    assert not ready(hero)


def test_its_speed_may_be_left_alone() -> None:
    # 13 < 14 fails: 5 feet from the Barbarian, with all 30 feet to walk.
    world, hero, foe = fight(13, hold="0")
    assert turn(world, foe) == 30
    assert hero.distance_to(foe) == 5


def test_a_foe_beside_the_barbarian_moves_to_another_space_beside_it() -> None:
    world, hero, foe = fight(13, cell=1)
    # Its own space is occupied, by itself.
    assert turn(world, foe) == 0
    assert foe.position != Cell(1, 0)
    assert hero.distance_to(foe) == 5


def test_the_nearest_space_when_none_beside_the_barbarian_is_free() -> None:
    world, hero, foe = fight(13, cell=5)
    around = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if (x, y) != (0, 0)]
    for x, y in around:
        blocker = other(f"Ally {x} {y}", 0)
        blocker.position = Cell(x, y)
        world.seat(blocker, "heroes")
    turn(world, foe)
    # All eight squares at 5 feet are filled, so one at 10; and of those the
    # nearest to where it stood, 25 feet away: 15 feet from there.
    assert hero.distance_to(foe) == 10
    assert max(abs(foe.position.x - 5), abs(foe.position.y)) == 3


@pytest.mark.parametrize(
    ("cell", "saves", "feet", "left"), [(6, (13,), 5, False), (7, (), 35, True)]
)
def test_within_30_feet(
    cell: int, saves: tuple[int, ...], feet: int, left: bool
) -> None:
    world, hero, foe = fight(*saves, cell=cell)
    turn(world, foe)
    # 6 squares are 30 feet, from where it is brought to 5; 7 are 35, where it stays.
    assert hero.distance_to(foe) == feet
    assert ready(hero) is left


def test_nothing_out_of_a_rage_or_against_a_foe_not_seen() -> None:
    # No save is scripted, and the foe has its 30 feet each time.
    world, hero, foe = fight(raging=False)
    assert turn(world, foe) == 30
    assert ready(hero)
    world, hero, foe = fight()
    foe.effects.apply(Invisible(foe))
    assert turn(world, foe) == 30
    assert ready(hero)


def test_one_reaction_until_the_barbarian_s_next_turn() -> None:
    world, hero, foe = fight(14, 13)
    second = other("Second", 3, LATER)
    world.seat(second, "foes")
    turn(world, foe)
    # The Reaction went on the first foe, which saved with its 14.
    assert turn(world, second) == 30
    assert second.position == Cell(3, 0)
    # The Rage is extended on round 2's turn, and the 13 fails.
    rage = active_rage(hero)
    assert rage is not None
    at(world, 2, HERO)
    rage.refresh()
    turn(world, hero, 2)
    assert turn(world, foe, 2) == 0
    assert hero.distance_to(foe) == 5


def test_the_policy_says_whose_turns() -> None:
    world, hero, _ = fight()
    ally = other("Ally", 3, LATER)
    world.seat(ally, "heroes")
    # Enemies, unless it says otherwise.
    assert turn(world, ally) == 30
    assert ready(hero)
    world, hero, foe = fight(13, creatures="allies", hold="0")
    ally = other("Ally", 3, LATER)
    world.seat(ally, "heroes")
    assert turn(world, foe) == 30
    assert foe.position == Cell(4, 0)
    # The ally's 13 fails too: over to the Barbarian, and free to move.
    assert turn(world, ally) == 30
    assert hero.distance_to(ally) == 5


def test_the_profile() -> None:
    _, hero, _ = fight()
    # No Speed for the turn, unless it saves against 8 + 3 + 3 = 14.
    assert BranchesOfTheTree.DEBUFF_PROFILE.of(BranchesOfTheTree(hero)) == Perturbation(
        speed=0,
        targets="target",
        duration=Duration.until_end_of_current_turn(),
        save=Save(Ability.STRENGTH, 14),
    )
