"""Elemental Attunement (XPHB 106): "At the start of your turn, you can expend 1 Focus
Point to imbue yourself with elemental energy. The energy lasts for 10 minutes or until
you have the Incapacitated condition. Reach. When you make an Unarmed Strike, your reach
is 10 feet greater than normal. Elemental Strikes. Whenever you hit with your Unarmed
Strike, you can cause it to deal your choice of Acid, Cold, Fire, Lightning, or Thunder
damage rather than its normal damage type. When you deal one of these types with it, you
can also force the target to make a Strength saving throw. On a failed save, you can
move the target up to 10 feet toward or away from you."

The Monk of `monk_fixtures.py` hits AC 15 with a 12, for 1, and has five Focus Points
and a DC of 8 + 2 + 3 = 13, which the foe's d20 alone is held to, on the world's script.
"""

from collections.abc import Iterable

import pytest

from dndsim.apl.apl import Entry
from dndsim.conditions.stunned import Stunned
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.damage import resolve_damage
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.monk.elements.attuned import STRIKES, Attuned
from dndsim.features.classes.monk.elements.elemental_attunement import (
    ElementalAttunement,
)
from dndsim.features.classes.monk.empowered_strikes import EmpoweredStrikes
from dndsim.rules.enums import DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import Immune, Resists
from monk_fixtures import HERO, fight, monk, one, points
from weapon_fixtures import QUARTERSTAFF

ID = ElementalAttunement.ID


class Idle:
    """A policy that ends the turn."""

    def choose(self, actor: Creature, offers: object) -> None:
        return None


def turn(world: World, creature: Creature, round_number: int = 1) -> None:
    """A whole turn, with nothing done in it."""
    take_turn(world, creature, round_number, policy=Idle(), rng=ScriptedRng([]))


def attuned(
    rolls: Iterable[int] = (),
    *features: type[Feature],
    foe: Creature | None = None,
    way: str = "away",
    **how: str,
) -> tuple[World, Creature, Creature]:
    """The Monk after its first turn, its strikes made as `way` and `how` say."""
    given = tuple({"way": way, **how}.items())
    rows: list[Entry] = [
        Entry(ID),
        Entry(STRIKES, with_=given),
        *(Entry(f.ID) for f in features),
    ]
    world, hero, foe = fight(
        *features,
        ElementalAttunement,
        rolls=rolls,
        entries=rows,
        foes=(foe or one("Foe"),),
    )
    turn(world, hero)
    return world, hero, foe


def held(creature: Creature) -> bool:
    return any(isinstance(effect, Attuned) for effect in creature.effects)


def punch(strike: Strike, hero: Creature, foe: Creature) -> None:
    strike(hero, foe, [12], weapon=UNARMED_STRIKE)


def test_a_point_at_the_start_of_the_turn_and_no_second() -> None:
    world, hero, foe = attuned()
    assert held(hero)
    turn(world, foe)
    turn(world, hero, 2)
    # 5 - 1, once for all of it.
    assert points(hero) == 4


@pytest.mark.parametrize("case", ["declined", "no point", "incapacitated"])
def test_not_otherwise(case: str) -> None:
    declined = case == "declined"
    world, hero, foe = fight(ElementalAttunement, entries=[] if declined else None)
    if case == "no point":
        hero.resources.spend("monk.monks_focus", 5)
    if case == "incapacitated":
        hero.effects.apply(Stunned(hero, caster=foe))
    before = points(hero)
    turn(world, hero)
    assert not held(hero)
    assert points(hero) == before


def test_it_lasts_ten_minutes() -> None:
    world, hero, _ = attuned()
    # 10 minutes are 100 rounds of 6 seconds: from round 1 to round 101.
    world.clock.expire_before(TimeKey(100, HERO, TurnPhase.END))
    assert held(hero)
    world.clock.expire_before(TimeKey(101, HERO, TurnPhase.START))
    assert not held(hero)


@pytest.mark.parametrize("how", ["stunned", "down"])
def test_or_until_incapacitated(how: str) -> None:
    _, hero, foe = attuned()
    if how == "stunned":
        hero.effects.apply(Stunned(hero, caster=foe))
    else:
        resolve_damage(hero, {DamageType.FORCE: 60}, rng=ScriptedRng([]))
    assert not held(hero)


def test_ten_feet_more_reach_for_the_unarmed_strike_alone() -> None:
    _, hero, _ = attuned()
    # 5 + 10, and 5.
    assert hero.reach_with(UNARMED_STRIKE) == 15
    assert hero.reach_with(QUARTERSTAFF) == 5


@pytest.mark.parametrize(
    ("way", "feet", "start", "to"),
    [
        ("away", "10", 1, 3),  # 5 feet off, and 10 more.
        ("away", "5", 1, 2),
        ("away", "30", 1, 3),
        ("toward", "10", 3, 1),  # 15 feet off, and 10 less.
    ],
)
def test_a_failed_save_moves_the_target(
    strike: Strike, way: str, feet: str, start: int, to: int
) -> None:
    foe = one("Foe", cell=Cell(start, 0))
    # 12 fails against 13.
    _, hero, _ = attuned([12], foe=foe, way=way, feet=feet)
    punch(strike, hero, foe)
    # 60 - 1.
    assert (foe.position, foe.hp) == (Cell(to, 0), 59)


def test_a_successful_save_does_not(strike: Strike) -> None:
    _, hero, foe = attuned([13])
    punch(strike, hero, foe)
    assert foe.position == Cell(1, 0)


def test_the_strike_deals_the_type_chosen(strike: Strike) -> None:
    _, hero, foe = attuned(way="none", element="cold")
    foe.attach(Resists(foe, DamageType.COLD))
    punch(strike, hero, foe)
    # 1 // 2 is nothing, and `none` asks for no save.
    assert foe.hp == 60


def test_no_save_when_none_of_it_is_dealt(strike: Strike) -> None:
    _, hero, foe = attuned()
    foe.attach(Immune(foe, DamageType.THUNDER))
    punch(strike, hero, foe)
    # Immune to the 1: 60 - 0.
    assert (foe.hp, foe.position) == (60, Cell(1, 0))


def test_it_goes_before_force(strike: Strike) -> None:
    _, hero, foe = attuned([12], EmpoweredStrikes)
    foe.attach(Immune(foe, DamageType.FORCE))
    punch(strike, hero, foe)
    # 60 - 1.
    assert (foe.hp, foe.position) == (59, Cell(3, 0))


def test_a_miss_and_a_weapon_do_neither(strike: Strike) -> None:
    _, hero, foe = attuned()
    # 11 + 3 = 14 misses.
    missed = strike(hero, foe, [11], weapon=UNARMED_STRIKE)
    assert missed.outcome is Outcome.MISS
    strike(hero, foe, [12, 4], weapon=QUARTERSTAFF)
    # 60 - 4.
    assert (foe.hp, foe.position) == (56, Cell(1, 0))


def test_nor_a_strike_of_one_that_is_not_attuned(strike: Strike) -> None:
    _, hero, foe = fight(ElementalAttunement, hero=monk())
    punch(strike, hero, foe)
    assert foe.position == Cell(1, 0)
