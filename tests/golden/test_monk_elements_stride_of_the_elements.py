"""Stride of the Elements (XPHB 106): "While your Elemental Attunement is active, you
also have a Fly Speed and a Swim Speed equal to your Speed."

The Monk of `monk_fixtures.py` has a Speed of 30 feet.
"""

from dndsim.conditions.grappled import Grappled
from dndsim.conditions.stunned import Stunned
from dndsim.creatures.effects import Effect
from dndsim.features.classes.monk.elements.attuned import Attuned
from dndsim.features.classes.monk.elements.stride_of_the_elements import (
    StrideOfTheElements,
)
from monk_fixtures import fight


class Hastened(Effect):
    """10 feet more Speed."""

    __slots__ = ()

    ID = "test.hastened"

    @property
    def speed_change_ft(self) -> int:
        return 10


def test_both_while_attuned() -> None:
    _, hero, foe = fight(StrideOfTheElements)
    assert (hero.fly_speed_ft, hero.swim_speed_ft) == (0, 0)
    hero.effects.apply(Attuned(hero))
    # Each is its 30.
    assert (hero.fly_speed_ft, hero.swim_speed_ft) == (30, 30)
    hero.effects.apply(Stunned(hero, caster=foe))
    assert (hero.fly_speed_ft, hero.swim_speed_ft) == (0, 0)


def test_they_change_as_speed_does() -> None:
    _, hero, foe = fight(StrideOfTheElements)
    hero.effects.apply(Attuned(hero))
    hero.effects.apply(Hastened(hero))
    # 30 + 10.
    assert (hero.speed_ft, hero.fly_speed_ft, hero.swim_speed_ft) == (40, 40, 40)
    hero.effects.apply(Grappled(hero, caster=foe))
    assert (hero.speed_ft, hero.fly_speed_ft, hero.swim_speed_ft) == (0, 0, 0)


def test_no_other_effect_gives_or_takes_them() -> None:
    _, hero, _ = fight(StrideOfTheElements)
    other = hero.effects.apply(Hastened(hero))
    assert hero.fly_speed_ft == 0
    hero.effects.apply(Attuned(hero))
    assert other is not None
    hero.effects.remove(other)
    # 30 still.
    assert hero.fly_speed_ft == 30
