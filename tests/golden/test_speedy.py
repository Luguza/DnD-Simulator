"""Speedy (XPHB 208): "Your Speed increases by 10 feet. [...] When you take the Dash
action on your turn, Difficult Terrain doesn't cost you extra movement for the rest of
that turn. [...] Opportunity Attacks have Disadvantage against you."

Everybody has a Speed of 30 feet, so the hero's is 40. Another creature's space is
Difficult Terrain (XPHB "Moving around Other Creatures"), and a Huge one's can be passed
through. The foe has Strength 16: a longsword at +6 for 1d8 + 3 against AC 15.
"""

from mastery_fixtures import FOES, HERO, LATER, at, fighter, seated

from dndsim.actions.dash import Dash
from dndsim.actions.move import Move
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.feats.speedy import Speedy
from dndsim.rules.enums import MovementRule, Size
from golden_harness import Strike
from weapon_fixtures import LONGSWORD

SURE: MovementRule = MovementRule.IGNORES_DIFFICULT_TERRAIN


def fight() -> tuple[World, Creature, Creature]:
    """The hero at 0 on its turn, a Huge foe over cells 1 to 3, one to each side of
    the line to the goal at 5."""
    hero = fighter("Hero", seat=HERO)
    hero.attach(Speedy(hero))
    huge = fighter("Huge", cell=1, size=Size.HUGE)
    huge.position = Cell(1, -1)
    goal = fighter("Goal", cell=5)
    world = seated([hero], [huge, goal])
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, goal


def dash(hero: Creature) -> None:
    Dash(hero).execute(rng=ScriptedRng([]))


def spent(world: World, hero: Creature, goal: Creature) -> int:
    """The feet of movement a walk to `goal` takes."""
    before = hero.economy.movement_ft
    Move(hero, goal, world=world).execute(rng=ScriptedRng([]))
    assert hero.distance_to(goal) == 5
    return before - hero.economy.movement_ft


def test_10_feet_more_and_10_more_of_a_dash() -> None:
    _, hero, _ = fight()
    # 30 + 10 = 40, and the Dash's 40.
    assert (hero.speed_ft, hero.economy.movement_ft) == (40, 40)
    dash(hero)
    assert hero.economy.movement_ft == 80


def test_after_a_dash_difficult_terrain_costs_nothing_extra() -> None:
    world, hero, goal = fight()
    # Around the Huge creature, 5 squares at 5 feet.
    assert spent(world, hero, goal) == 25
    world, hero, goal = fight()
    dash(hero)
    # Through it, 4 squares at 5 feet.
    assert spent(world, hero, goal) == 20


def test_for_the_rest_of_that_turn() -> None:
    world, hero, _ = fight()
    assert SURE not in hero.movement_rules
    dash(hero)
    assert SURE in hero.movement_rules
    at(world, 1, HERO, TurnPhase.END)
    assert SURE not in hero.movement_rules
    # A Dash on somebody else's turn gives none.
    at(world, 1, FOES)
    hero.economy.turn_started(hero.speed_ft)
    dash(hero)
    assert SURE not in hero.movement_rules


def test_opportunity_attacks_have_disadvantage_and_no_others(strike: Strike) -> None:
    hero = fighter("Hero", seat=HERO)
    hero.attach(Speedy(hero))
    foe = fighter("Foe", LONGSWORD, strength=16, cell=1)
    ally = fighter("Ally", seat=LATER, cell=2)
    seated([hero, ally], [foe])
    # The lower of 19 and 8: 8 + 6 = 14 misses.
    assert strike(foe, hero, [19, 8], opportunity=True).damage_dealt == 0
    # One d20, for 5 + 3 = 8; and against somebody else the same.
    assert strike(foe, hero, [9, 5]).damage_dealt == 8
    assert strike(foe, ally, [9, 5], opportunity=True).damage_dealt == 8
