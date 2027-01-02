"""The fight the goldens of the Psi Warrior's features share.

Everybody has 10 in each score not named, AC 15 and 60 hit points. The Psi Warrior
has Strength 16 and Intelligence 16, +3 each, a longsword for 1d8 + 3 Slashing, and
acts at 15; the foes act at 10 and its allies at 8. Its Psionic Energy Dice are the
Psi Warrior Energy Dice table's (XPHB 98): level 3, four d6; 5, six d8; 9, eight d8;
11, eight d10.
"""

from collections.abc import Iterable
from types import MappingProxyType
from typing import Final

from mastery_fixtures import FOES, HERO, at

from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import Rng, ScriptedRng
from dndsim.core.timeline import InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.psi_warrior.psionic_power import ENERGY
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import LONGSWORD

__all__ = ["bind", "dice", "one", "psi", "seated", "take"]

_SCORES: Final = dict.fromkeys(Ability, 10)


def one(
    name: str,
    *,
    cell: int = 0,
    seat: InitiativeKey = FOES,
    strength: int = 10,
    intelligence: int = 10,
    level: int = 5,
    hp: int = 60,
    weapon: Weapon | None = None,
) -> Creature:
    """A creature at `Cell(cell, 0)`."""
    scores = {Ability.STRENGTH: strength, Ability.INTELLIGENCE: intelligence}
    return Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType(_SCORES | scores), max_hp=hp, level=level
        ),
        position=Cell(cell, 0),
        weapon=weapon,
        armour=Armour.natural(15),
        initiative=seat,
    )


def psi(
    *, level: int = 5, intelligence: int = 16, weapon: Weapon | None = LONGSWORD
) -> Creature:
    """The Psi Warrior, with none of its features."""
    return one(
        "Hero",
        seat=HERO,
        strength=16,
        intelligence=intelligence,
        level=level,
        weapon=weapon,
    )


def seated(
    heroes: Iterable[Creature], foes: Iterable[Creature], rng: Rng | None = None
) -> World:
    """Round 1, on the Psi Warrior's turn; handlers and follow-ups roll on `rng`."""
    world = World(rng=rng)
    for each in heroes:
        world.seat(each, "heroes")
    for each in foes:
        world.seat(each, "foes")
    at(world, 1, HERO)
    return world


def bind(
    hero: Creature, world: World, *features: type[Feature], entries: Iterable[Entry]
) -> list[Feature]:
    """Attach `features`, whose policy is `entries` and holds its ground."""
    held = [feature(hero, tables=TABLES) for feature in features]
    for feature in held:
        hero.attach(feature)
    params = {name: f.PARAMS for f in features for name in f.provides()}
    policy = Apl(entries, actions=params, params=params)
    hero.dispatcher.bind(gate=policy.bind(hero, world))
    return held


def dice(hero: Creature) -> int:
    """How many Psionic Energy Dice are left."""
    return hero.resources[ENERGY].current


def take(
    world: World, hero: Creature, feature: type[Feature], action: str, **chosen: str
) -> bool:
    """On a turn's fresh budget, have a policy take `action` of `feature`'s if it can;
    whether it could."""
    hero.economy.turn_started(hero.speed_ft)
    policy = Apl(
        [Entry(action, with_=tuple(chosen.items()), move="hold")],
        actions=feature.COMMANDS,
        params=dict.fromkeys(feature.COMMANDS, feature.PARAMS),
    ).bind(hero, world)
    command = policy.choose(hero, offers(world, hero))
    if command is None:
        return False
    command.execute(rng=ScriptedRng([]))
    return True
