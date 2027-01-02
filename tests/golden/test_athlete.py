"""Athlete (XPHB 202): "Hop Up. When you have the Prone condition, you can right
yourself with only 5 feet of movement."

Everybody has a Speed of 30 feet.
"""

from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.stand_up import StandUp
from dndsim.conditions.prone import Prone
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.features.feats.athlete import Athlete
from dndsim.rules.enums import Condition


def prone(*, athlete: bool) -> Creature:
    """The hero, Prone, as its turn starts."""
    hero = fighter("Hero", seat=HERO)
    seated([hero], [fighter("Foe", cell=1)])
    if athlete:
        hero.attach(Athlete(hero))
    hero.effects.apply(Prone(hero))
    hero.economy.turn_started(hero.speed_ft)
    return hero


def stand(hero: Creature) -> int:
    """Stands up, and returns the movement left."""
    StandUp(hero).execute(rng=ScriptedRng([]))
    assert not hero.has_condition(Condition.PRONE)
    return hero.economy.movement_ft


def test_it_stands_up_for_5_feet() -> None:
    # 30 - 5, where anybody else has 30 - 15.
    assert stand(prone(athlete=True)) == 25
    assert stand(prone(athlete=False)) == 15


def test_the_last_5_feet_are_enough() -> None:
    hero = prone(athlete=True)
    hero.economy.move(25)
    # 30 - 25 - 5.
    assert stand(hero) == 0


def test_less_than_5_feet_are_not() -> None:
    hero = prone(athlete=True)
    hero.economy.move(30)
    assert not StandUp(hero).is_legal()
