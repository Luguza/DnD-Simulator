"""The fight the goldens of the Battle Master's maneuvers share.

Everybody has 10 in each score not named, AC 15 and 60 hit points. The Battle Master
is level 5 with Strength 16, +3, and proficiency +3: a longsword at +6 for 1d8 + 3
Slashing, so against AC 15 an 8 misses and a 9 hits. Its four Superiority Dice are
d8s, five from level 7, d10s from 10, and its maneuvers' DC is 8 + 3 + 3 = 14. It acts
at 15, the foes at 10 and its allies at 8.

What an attack or a Command rolls is on the script given to `strike` or `take()`, the
die on the attack's damage included; what a follow-up rolls, a save, is `rolls`.
"""

from collections.abc import Iterable, Mapping, Sequence
from types import MappingProxyType
from typing import Final

from mastery_fixtures import FOES, HERO, at

from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    SUPERIORITY,
    CombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.improved_combat_superiority import (
    ImprovedCombatSuperiority,
)
from dndsim.rules.enums import Ability, Size
from weapon_fixtures import LONGSWORD

__all__ = ["battle_master", "dice", "fight", "one", "take"]

_SCORES: Final = dict.fromkeys(Ability, 10)


def one(
    name: str,
    *,
    cell: int = 1,
    seat: InitiativeKey = FOES,
    scores: Mapping[Ability, int] = MappingProxyType({}),
    level: int = 5,
    hp: int = 60,
    ac: int = 15,
    size: Size = Size.MEDIUM,
    weapon: Weapon | None = None,
) -> Creature:
    """A creature at `Cell(cell, 0)`, its Reaction ready."""
    return Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType(_SCORES | dict(scores)),
            max_hp=hp,
            level=level,
            size=size,
        ),
        position=Cell(cell, 0),
        weapon=weapon,
        armour=Armour.natural(ac),
        initiative=seat,
    )


def battle_master(
    *,
    level: int = 5,
    strength: int = 16,
    dexterity: int = 10,
    weapon: Weapon | None = LONGSWORD,
) -> Creature:
    """The Battle Master at `Cell(0, 0)`, with none of its features."""
    return one(
        "Hero",
        cell=0,
        seat=HERO,
        scores={Ability.STRENGTH: strength, Ability.DEXTERITY: dexterity},
        level=level,
        weapon=weapon,
    )


def fight(
    *maneuvers: type[Feature],
    rolls: Iterable[int] = (),
    hero: Creature | None = None,
    foes: Sequence[Creature] = (),
    allies: Iterable[Creature] = (),
    entries: Iterable[Entry] | None = None,
    superior: bool = True,
) -> tuple[World, Creature, Creature]:
    """Round 1, on the Battle Master's turn with its budget fresh: the world, the
    Battle Master and the first foe, by default one beside it.

    It has Combat Superiority (unless not `superior`), the d10 from level 10, and
    `maneuvers`, attached in that order; `entries` are its policy's rows, by default
    a bare one for each id `maneuvers` provide, and none is a refusal of all."""
    hero = battle_master() if hero is None else hero
    foes = foes or (one("Foe"),)
    world = World(rng=ScriptedRng(rolls))
    for each in (hero, *allies):
        world.seat(each, "heroes")
    for each in foes:
        world.seat(each, "foes")
    at(world, 1, HERO)
    hero.economy.turn_started(hero.speed_ft)
    held: tuple[type[Feature], ...] = (CombatSuperiority,) if superior else ()
    if hero.stats.level >= 10:
        held += (ImprovedCombatSuperiority,)
    for feature in (*held, *maneuvers):
        hero.attach(feature(hero))
    params = {name: f.PARAMS for f in maneuvers for name in sorted(f.provides())}
    rows = [Entry(name) for name in params] if entries is None else entries
    policy = Apl(rows, actions=params, params=params)
    hero.dispatcher.bind(gate=policy.bind(hero, world))
    return world, hero, foes[0]


def dice(hero: Creature) -> int:
    """How many Superiority Dice are left."""
    return hero.resources[SUPERIORITY].current


def take(
    world: World,
    hero: Creature,
    maneuver: type[Feature],
    *,
    rolls: Iterable[int] = (),
    **chosen: str,
) -> bool:
    """Have a policy take the one Command of `maneuver` with `chosen`, on what is left
    of the turn's budget and with every one of `rolls`; whether it could."""
    (action,) = maneuver.COMMANDS
    policy = Apl(
        [Entry(action, with_=tuple(chosen.items()), move="hold")],
        actions=[action],
        params={action: maneuver.PARAMS},
    ).bind(hero, world)
    command = policy.choose(hero, offers(world, hero))
    if command is None:
        return False
    rng = ScriptedRng(rolls)
    command.execute(rng=rng)
    assert rng.exhausted
    return True
