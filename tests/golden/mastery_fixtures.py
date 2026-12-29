"""The fight the goldens of the weapon mastery properties share.

Everybody is level 5 (proficiency +3) with 10 in each score not named, AC 15 and
60 hit points, and has mastered every weapon it holds unless told otherwise. The
hero acts at 15, the foes at 10 and a second wielder at 8.
"""

from collections.abc import Iterable
from types import MappingProxyType
from typing import Any, Final

from dndsim.apl.apl import Apl, Entry
from dndsim.core.geometry import Cell
from dndsim.core.rng import Rng
from dndsim.core.timeline import InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.rules.enums import Ability, Size

HERO: Final = InitiativeKey(15, 10, player_character=True, tiebreak=0.5)
FOES: Final = InitiativeKey(10, 10, player_character=False, tiebreak=0.5)
LATER: Final = InitiativeKey(8, 10, player_character=True, tiebreak=0.5)


def fighter(
    name: str,
    *held: Weapon,
    seat: InitiativeKey = FOES,
    cell: int = 0,
    strength: int = 10,
    dexterity: int = 10,
    hp: int = 60,
    size: Size = Size.MEDIUM,
    masters: bool = True,
) -> Creature:
    """A creature at `Cell(cell, 0)` with `held` in its main hand and the other."""
    scores = dict.fromkeys(Ability, 10) | {
        Ability.STRENGTH: strength,
        Ability.DEXTERITY: dexterity,
    }
    weapon, off_hand = (*held, None, None)[:2]
    return Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType(scores),
            max_hp=hp,
            level=5,
            size=size,
            mastered_weapons=frozenset(w.name for w in held if masters),
        ),
        position=Cell(cell, 0),
        weapon=weapon,
        off_hand=off_hand,
        armour=Armour.natural(15),
        initiative=seat,
    )


def seated(
    heroes: Iterable[Creature], foes: Iterable[Creature], rng: Rng | None = None
) -> World:
    """Round 1, on the hero's turn; what follows an attack rolls on `rng`."""
    world = World(rng=rng)
    for one in heroes:
        world.seat(one, "heroes")
    for one in foes:
        world.seat(one, "foes")
    at(world, 1, HERO)
    return world


def at(
    world: World,
    round_number: int,
    seat: InitiativeKey,
    phase: TurnPhase = TurnPhase.START,
) -> None:
    """Bring the clock to a turn's start, or past its end."""
    key = TimeKey(round_number, seat, phase)
    if phase is TurnPhase.END:
        world.clock.expire_after(key)
        return
    world.clock.expire_before(key)
    for one in world:
        one.dispatcher.resets.turn_started(own=one.initiative == seat)


def give(
    owner: Creature,
    world: World,
    feature: type[Feature],
    *,
    declines: bool = False,
    **chosen: Any,
) -> Feature:
    """Attach `feature`; the policy takes what it gates with `chosen`, or never."""
    held = feature(owner)
    owner.attach(held)
    gates = sorted(feature.provides())
    with_ = tuple((name, str(value)) for name, value in chosen.items())
    apl = Apl(
        [] if declines else [Entry(gate, with_=with_) for gate in gates],
        actions=gates,
        params=dict.fromkeys(gates, feature.PARAMS),
    )
    owner.dispatcher.bind(gate=apl.bind(owner, world))
    return held
