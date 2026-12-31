"""Psi-Powered Leap (XPHB 99): "As a Bonus Action, you gain a Fly Speed equal to twice
your Speed until the end of the current turn. Once you take this Bonus Action, you can't
do so again until you finish a Short or Long Rest unless you expend a Psionic Energy Die
(no action required) to restore your use of it."

The Psi Warrior is level 7, with six dice and a Speed of 30 feet.
"""

from typing import ClassVar

import pytest
from mastery_fixtures import HERO, at
from psi_fixtures import bind, dice, one, psi, seated, take

from dndsim.conditions.grappled import Grappled
from dndsim.core.timeline import TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.engine.world import World
from dndsim.features.classes.fighter.psi_warrior.psi_powered_leap import PsiPoweredLeap
from dndsim.features.classes.fighter.psi_warrior.psionic_power import (
    ENERGY,
    PsionicPower,
)
from dndsim.features.classes.fighter.psi_warrior.soaring import RestoreLeap
from dndsim.rules.enums import ActionCost, RecoveryTrigger

LEAP, RESTORE = PsiPoweredLeap.ID, RestoreLeap.ID


class Hurried(Effect):
    """10 feet more Speed."""

    __slots__ = ()

    ID = "test.hurried"
    FEET: ClassVar[int] = 10

    @property
    def speed_change_ft(self) -> int:
        return self.FEET


class Slowed(Hurried):
    """10 feet less."""

    __slots__ = ()

    ID = "test.slowed"
    FEET = -10


class Halved(Hurried):
    """5 feet more Speed, and then half of it."""

    __slots__ = ()

    ID = "test.halved"
    SPEED_HALVED = True
    FEET = 5


def fight(*, powered: bool = True) -> tuple[World, Creature]:
    hero = psi(level=7)
    world = seated([hero], [one("Foe", cell=20)])
    features = (PsionicPower, PsiPoweredLeap)
    bind(hero, world, *features[not powered :], entries=[])
    return world, hero


def leaps(world: World, hero: Creature, action: str = LEAP) -> bool:
    return take(world, hero, PsiPoweredLeap, action)


def test_twice_its_speed_in_the_air_this_turn() -> None:
    world, hero = fight()
    assert leaps(world, hero)
    # 2 x 30 = 60; its Speed is what it was, and the turn has 60 feet of movement.
    assert (hero.fly_speed_ft, hero.speed_ft) == (60, 30)
    assert hero.economy.movement_ft == 60
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert hero.economy.can_spend(ActionCost.ACTION)
    assert dice(hero) == 6
    # "until the end of the current turn".
    at(world, 1, HERO, TurnPhase.END)
    assert (hero.fly_speed_ft, hero.pace_ft) == (0, 30)


def test_feet_already_walked_are_spent() -> None:
    world, hero = fight()
    assert leaps(world, hero)
    hero.economy.move(20)
    # 60 - 20 = 40.
    assert hero.economy.movement_ft == 40


@pytest.mark.parametrize(
    ("change", "feet"),
    # 2 x (30 + 10) = 80, 2 x (30 - 10) = 40, and 2 x 17, half of
    # 30 + 5 rounded down, = 34.
    [(Hurried, 80), (Slowed, 40), (Halved, 34)],
)
def test_twice_the_speed_as_it_is_now(change: type[Effect], feet: int) -> None:
    world, hero = fight()
    hero.effects.apply(change(hero))
    assert leaps(world, hero)
    assert (hero.fly_speed_ft, hero.economy.movement_ft) == (feet, feet)


def test_twice_no_speed_is_none() -> None:
    world, hero = fight()
    holder = one("Holder", cell=1)
    world.seat(holder, "foes")
    hero.effects.apply(Grappled(hero, caster=holder))
    leaps(world, hero)
    # 2 x 0.
    assert (hero.fly_speed_ft, hero.economy.movement_ft) == (0, 0)


def test_one_use_and_a_die_restores_it() -> None:
    world, hero = fight()
    # Nothing to restore yet.
    assert not leaps(world, hero, RESTORE)
    assert leaps(world, hero)
    assert not leaps(world, hero)
    assert leaps(world, hero, RESTORE)
    # No action required, and one die of the 6.
    assert hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert dice(hero) == 5
    assert not leaps(world, hero, RESTORE)
    assert leaps(world, hero)
    hero.resources.spend(ENERGY, 5)
    assert not leaps(world, hero, RESTORE)


@pytest.mark.parametrize(
    "rest", [RecoveryTrigger.SHORT_REST, RecoveryTrigger.LONG_REST]
)
def test_a_rest_gives_the_use_back(rest: RecoveryTrigger) -> None:
    world, hero = fight(powered=False)
    assert leaps(world, hero)
    # With no dice at all, neither at once nor for one.
    assert not leaps(world, hero)
    assert not leaps(world, hero, RESTORE)
    hero.resources.recover(rest)
    assert leaps(world, hero)
