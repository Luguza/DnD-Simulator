"""Divine Fury (XPHB 57): "On each of your turns while your Rage is active, the first
creature you hit with a weapon or an Unarmed Strike takes extra damage equal to 1d6
plus half your Barbarian level (round down). The extra damage is Necrotic or Radiant;
you choose the type each time you deal the damage."

The Barbarian is level 5 with Strength 16 and a greatsword: +6 against AC 15, so an 8
misses and a 9 hits, for 2d6 + 3, with Rage Damage +2 (XPHB 51) in its Rage. Half of 5,
rounded down, is 2.
"""

import pytest
from mastery_fixtures import FOES, HERO, at

from dndsim.apl.apl import Apl, Entry
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.zealot.divine_fury import DivineFury
from dndsim.rules.enums import DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import RAGING, TABLES, WEAPON, Resists, creature
from weapon_fixtures import GREATSWORD

FURY = DivineFury.ID


def fight(
    *, level: int = 5, raging: bool = True, chosen: str | None = None
) -> tuple[World, Creature, Creature, Rage]:
    """The Barbarian on its turn, its foe, and its Rage. `chosen` is the type the
    policy's entry names; without one there is no entry."""
    hero = creature("Hero", strength=16, level=level, ac=None, weapon=GREATSWORD)
    foe = creature("Foe", cell=1, hp=200)
    hero.initiative, foe.initiative = HERO, FOES
    world = World()
    world.seat(hero, "heroes")
    world.seat(foe, "foes")
    at(world, 1, HERO)
    rage = Rage(hero, tables=TABLES)
    hero.attach(rage)
    hero.attach(DivineFury(hero, tables=TABLES))
    entries = [] if chosen is None else [Entry(FURY, with_=(("type", chosen),))]
    policy = Apl(entries, actions=[FURY], params={FURY: DivineFury.PARAMS})
    hero.dispatcher.bind(gate=policy.bind(hero, world))
    hero.economy.turn_started(hero.speed_ft)
    if raging:
        rage.enter().execute(rng=ScriptedRng([]))
    return world, hero, foe, rage


def test_the_first_hit_of_the_turn_and_no_other(strike: Strike) -> None:
    _, hero, foe, _ = fight()
    # A miss is no hit: 8 + 6 = 14.
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    # 4 + 5 + 3 = 12; +2; 6 + 2 = 8.
    struck = strike(hero, foe, [9, 4, 5, 6])
    assert struck.parts_by_source == {WEAPON: 12, RAGING: 2, FURY: 8}
    assert struck.damage_dealt == 22
    # 1 + 1 + 3 = 5 and 2 on the next hit.
    struck = strike(hero, foe, [9, 1, 1])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2}


def test_a_critical_hit_doubles_the_die_alone(strike: Strike) -> None:
    _, hero, foe, _ = fight()
    # 1 + 2 + 3 + 4 + 3 = 13; +2; 5 + 6 + 2 = 13.
    struck = strike(hero, foe, [20, 1, 2, 3, 4, 5, 6])
    assert struck.parts_by_source == {WEAPON: 13, RAGING: 2, FURY: 13}
    assert struck.damage_dealt == 28


def test_half_the_level(strike: Strike) -> None:
    _, hero, foe, _ = fight(level=10)
    # At level 10, +7, and Rage Damage is +3: 1 + 1 + 3 = 5; 3; 1 + 5 = 6.
    struck = strike(hero, foe, [9, 1, 1, 1])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 3, FURY: 6}


@pytest.mark.parametrize(
    ("chosen", "resisted", "dealt"),
    [
        (None, DamageType.RADIANT, 18),
        (None, DamageType.NECROTIC, 22),
        ("radiant", DamageType.RADIANT, 18),
        ("necrotic", DamageType.RADIANT, 22),
        ("necrotic", DamageType.NECROTIC, 18),
    ],
)
def test_the_type_is_the_policy_s_and_radiant_without_one(
    strike: Strike, chosen: str | None, resisted: DamageType, dealt: int
) -> None:
    _, hero, foe, _ = fight(chosen=chosen)
    foe.attach(Resists(foe, resisted))
    # 12 + 2 = 14 Slashing and 6 + 2 = 8 of the type: 22, or 14 + 4 = 18 where the
    # foe resists it.
    assert strike(hero, foe, [9, 4, 5, 6]).damage_dealt == dealt


def test_again_on_its_next_turn_and_not_on_another_s(strike: Strike) -> None:
    world, hero, foe, _ = fight()
    strike(hero, foe, [9, 1, 1, 1])
    at(world, 1, FOES)
    # An Opportunity Attack: 5 and 2.
    struck = strike(hero, foe, [9, 1, 1], opportunity=True)
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2}
    at(world, 2, HERO)
    # 3 + 2 = 5.
    struck = strike(hero, foe, [9, 1, 1, 3])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2, FURY: 5}


def test_an_unarmed_strike_has_it(strike: Strike) -> None:
    _, hero, foe, _ = fight()
    # 1 + 3 = 4; +2; 4 + 2 = 6.
    struck = strike(hero, foe, [9, 4], weapon=UNARMED_STRIKE)
    assert struck.parts_by_source == {WEAPON: 4, RAGING: 2, FURY: 6}


def test_only_while_the_rage_is_active(strike: Strike) -> None:
    _, hero, foe, rage = fight(raging=False)
    assert strike(hero, foe, [9, 1, 1]).parts_by_source == {WEAPON: 5}
    # Entered after that hit: the next is the first of the turn in a Rage.
    rage.enter().execute(rng=ScriptedRng([]))
    struck = strike(hero, foe, [9, 1, 1, 1])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2, FURY: 3}

    _, hero, foe, _ = fight()
    gone = Incapacitated(hero)
    hero.effects.apply(gone)
    hero.effects.remove(gone)
    assert strike(hero, foe, [9, 1, 1]).parts_by_source == {WEAPON: 5}
