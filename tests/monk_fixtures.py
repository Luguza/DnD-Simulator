"""The Monk Features table (XPHB 101), and the fight the goldens of its features
share.

Everybody has 10 in each score not named, AC 15 and 60 hit points. The Monk has
Dexterity 16, +3, and Wisdom 14, +2, no armor and nothing in its hands. At level 5 its
proficiency is +3, so it hits AC 15 with a 9 by Dexterity and with a 12 by Strength;
its Martial Arts die is a d8, it has five Focus Points, and the DC of its Focus
features is 8 + 2 + 3 = 13. It acts at 15, the foes at 10 and its allies at 8.

What a Command or an attack rolls is on the script given to `take()` or `strike`; what
a follow-up or a handler rolls is on `rolls`, the world's.
"""

from collections.abc import Iterable, Mapping, Sequence
from types import MappingProxyType
from typing import Any, Final

from dndsim.actions.base import LINEAGE
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.apl.apl import Apl, Entry
from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour, StatBlock
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.base import Feature, Tables
from dndsim.features.classes.monk.focus import FOCUS
from dndsim.features.classes.monk.monks_focus import MonksFocus
from dndsim.features.params import Param
from dndsim.rules.enums import Ability, Size

__all__ = [
    "ALLIES",
    "FOES",
    "HERO",
    "MONK_TABLES",
    "begin",
    "fight",
    "monk",
    "one",
    "points",
    "take",
]

MONK_TABLES: Final[Tables] = MappingProxyType(
    {
        ("Monk", None): ClassTable(
            "Monk",
            MappingProxyType(
                {
                    "Martial Arts": (Dice(1, 6),) * 4
                    + (Dice(1, 8),) * 6
                    + (Dice(1, 10),) * 6
                    + (Dice(1, 12),) * 4,
                    "Focus Points": (0, *range(2, 21)),
                    "Unarmored Movement": (0,)
                    + (10,) * 4
                    + (15,) * 4
                    + (20,) * 4
                    + (25,) * 4
                    + (30,) * 3,
                }
            ),
            None,
        ),
    }
)

HERO: Final = InitiativeKey(15, 16, player_character=True, tiebreak=0.5)
FOES: Final = InitiativeKey(10, 10, player_character=False, tiebreak=0.5)
ALLIES: Final = InitiativeKey(8, 10, player_character=True, tiebreak=0.5)
_BESIDE: Final = Cell(1, 0)


def one(
    name: str,
    *,
    cell: Cell = _BESIDE,
    seat: InitiativeKey = FOES,
    scores: Mapping[Ability, int] = MappingProxyType({}),
    level: int = 5,
    hp: int = 60,
    size: Size = Size.MEDIUM,
    armour: Armour | None = None,
    **kit: Any,
) -> Creature:
    """A creature at `cell`, by default 5 feet east of the Monk; `kit` is what
    `Creature` takes of equipment."""
    return Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType({**dict.fromkeys(Ability, 10), **scores}),
            max_hp=hp,
            level=level,
            size=size,
        ),
        position=cell,
        armour=Armour.natural(15) if armour is None else armour,
        initiative=seat,
        **kit,
    )


def monk(
    *,
    level: int = 5,
    strength: int = 10,
    wisdom: int = 14,
    armour: Armour = UNARMOURED,
    **kit: Any,
) -> Creature:
    """The Monk at `Cell(0, 0)`, with none of its features."""
    return one(
        "Hero",
        cell=Cell(0, 0),
        seat=HERO,
        scores={
            Ability.STRENGTH: strength,
            Ability.DEXTERITY: 16,
            Ability.WISDOM: wisdom,
        },
        level=level,
        armour=armour,
        player_character=True,
        **kit,
    )


def fight(
    *features: type[Feature],
    hero: Creature | None = None,
    foes: Sequence[Creature] = (),
    allies: Iterable[Creature] = (),
    entries: Iterable[Entry] | None = None,
    rolls: Iterable[int] = (),
) -> tuple[World, Creature, Creature]:
    """Round 1, as the Monk's turn starts: the world, the Monk and the first foe.

    It has Monk's Focus and `features`, in that order; `entries` are its policy's
    rows, by default a bare one for each id they provide, and none is a refusal of
    all."""
    hero = monk() if hero is None else hero
    foes = foes or (one("Foe"),)
    world = World(rng=ScriptedRng(rolls))
    for each in (hero, *allies):
        world.seat(each, "heroes")
    for each in foes:
        world.seat(each, "foes")
    held: tuple[type[Feature], ...] = (MonksFocus, *features)
    for feature in held:
        hero.attach(feature(hero, tables=MONK_TABLES))
    params = _params(hero)
    rows = [Entry(name) for name in params] if entries is None else entries
    policy = Apl(rows, actions=params, params=params).bind(hero, world)
    hero.dispatcher.bind(gate=policy)
    # As `builds/loader.py` arms a character.
    trigger = policy.namespace.trigger
    none = ScriptedRng([])
    armed = OpportunityAttacks(hero, world=world, rng=none, trigger=trigger)
    hero.attach(armed)
    begin(world, hero, 1)
    return world, hero, foes[0]


def _params(hero: Creature) -> Mapping[str, tuple[Param, ...]]:
    """As `builds/loader.py`: what a Command subclasses gives it its parameters too."""
    held = [each for each in hero.dispatcher.sources() if isinstance(each, Feature)]
    return {
        name: tuple(
            p
            for g in held
            if not {name, *LINEAGE.get(name, ())}.isdisjoint((*g.provides(), *g.RIDES))
            for p in g.PARAMS
        )
        for f in held
        for name in sorted(f.provides())
    }


def begin(world: World, creature: Creature, round_number: int) -> None:
    """Bring the clock to the start of `creature`'s turn, its budget fresh."""
    seat = creature.initiative
    world.clock.expire_before(TimeKey(round_number, seat, TurnPhase.START))
    for each in world:
        each.dispatcher.resets.turn_started(own=each is creature)
    creature.economy.turn_started(creature.speed_ft)


def points(hero: Creature) -> int:
    """How many Focus Points are left."""
    return hero.resources[FOCUS].current


def take(
    world: World, hero: Creature, action: str, faces: Iterable[int] = (), **chosen: str
) -> bool:
    """Have a policy take the Command `action` with `chosen`, on what is left of the
    turn's budget and with every one of `faces`; whether it could."""
    params = _params(hero)
    row = Entry(action, with_=tuple(chosen.items()), move="hold")
    policy = Apl([row], actions=params, params=params)
    command = policy.bind(hero, world).choose(hero, offers(world, hero))
    if command is None:
        return False
    rng = ScriptedRng(faces)
    command.execute(rng=rng)
    assert rng.exhausted
    return True
