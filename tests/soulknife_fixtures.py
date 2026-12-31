"""The Soulknife Energy Dice table (XPHB 135), and the fight the goldens of its
features share.

Everybody has 10 in each score not named, AC 15 and 60 hit points. The Soulknife has
Dexterity 16, +3, and nothing in its hands: a Psychic Blade is +6 at level 5 and +7 at
level 9, for 1d6 + 3 Psychic. It acts at 15, the foes at 10 and its allies at 8.
"""

from collections.abc import Iterable, Mapping, Sequence
from types import MappingProxyType
from typing import Any, Final

from dndsim.actions.attack import Attack
from dndsim.apl.apl import Apl, Entry
from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock
from dndsim.engine.attack import AttackResult
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.base import Feature, Tables
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY, PsionicPower
from dndsim.rules.enums import Ability, Size
from interaction_fixtures import TABLES
from weapon_fixtures import PSYCHIC_BLADE

__all__ = [
    "ALLIES",
    "FOES",
    "HERO",
    "SOULKNIFE_TABLES",
    "begin",
    "blade",
    "dice",
    "fight",
    "one",
    "soulknife",
    "take",
]

SOULKNIFE_TABLES: Final[Tables] = MappingProxyType(
    {
        **TABLES,
        ("Rogue", "Soulknife"): ClassTable(
            "Rogue (Soulknife)",
            MappingProxyType(
                {
                    "Die Size": (0, 0)
                    + (Dice(1, 6),) * 2
                    + (Dice(1, 8),) * 6
                    + (Dice(1, 10),) * 6
                    + (Dice(1, 12),) * 4,
                    "Number": (0, 0)
                    + (4,) * 2
                    + (6,) * 4
                    + (8,) * 4
                    + (10,) * 4
                    + (12,) * 4,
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
    dexterity: int = 10,
    level: int = 5,
    size: Size = Size.MEDIUM,
    skills: frozenset[str] = frozenset(),
    **kit: Any,
) -> Creature:
    """A creature at `cell`; `kit` is what `Creature` takes of equipment."""
    scores = {**dict.fromkeys(Ability, 10), Ability.DEXTERITY: dexterity}
    return Creature(
        name=name,
        stats=StatBlock(
            abilities=MappingProxyType(scores),
            max_hp=60,
            level=level,
            size=size,
            skills=skills,
            mastered_weapons=frozenset({PSYCHIC_BLADE.name}),
        ),
        position=cell,
        armour=Armour.natural(15),
        initiative=seat,
        **kit,
    )


def soulknife(*, level: int = 5, dexterity: int = 16, **more: Any) -> Creature:
    """The Soulknife at `Cell(0, 0)`, with none of its features."""
    return one(
        "Hero",
        cell=Cell(0, 0),
        seat=HERO,
        dexterity=dexterity,
        level=level,
        makes=(PSYCHIC_BLADE,),
        **more,
    )


def fight(
    *features: type[Feature],
    hero: Creature | None = None,
    foes: Sequence[Creature] = (),
    allies: Iterable[Creature] = (),
    entries: Iterable[Entry] | None = None,
    opaque: frozenset[Cell] = frozenset(),
) -> tuple[World, Creature, Creature]:
    """Round 1, as the Soulknife's turn starts: the world, the Soulknife and the
    first foe, by default one 5 feet to its east.

    It has Psionic Power and `features`, in that order; `entries` are its policy's
    rows, by default a bare one for each id `features` provide, and none is a refusal
    of all."""
    hero = soulknife() if hero is None else hero
    foes = foes or (one("Foe"),)
    world = World(opaque=opaque, rng=ScriptedRng([]))
    for each in (hero, *allies):
        world.seat(each, "heroes")
    for each in foes:
        world.seat(each, "foes")
    held: tuple[type[Feature], ...] = (PsionicPower, *features)
    for feature in held:
        hero.attach(feature(hero, tables=SOULKNIFE_TABLES))
    params = _params(features)
    rows = [Entry(name) for name in params] if entries is None else entries
    policy = Apl(rows, actions=params, params=params)
    hero.dispatcher.bind(gate=policy.bind(hero, world))
    begin(world, hero, 1)
    return world, hero, foes[0]


def _params(features: Iterable[type[Feature]]) -> Mapping[str, Any]:
    return {name: f.PARAMS for f in features for name in sorted(f.provides())}


def begin(world: World, creature: Creature, round_number: int) -> None:
    """Bring the clock to the start of `creature`'s turn, its budget fresh."""
    seat = creature.initiative
    world.clock.expire_before(TimeKey(round_number, seat, TurnPhase.START))
    for each in world:
        each.dispatcher.resets.turn_started(own=each is creature)
    creature.economy.turn_started(creature.speed_ft)


def dice(hero: Creature) -> int:
    """How many Psionic Energy Dice are left."""
    return hero.resources[ENERGY].current


def blade(
    world: World, hero: Creature, foe: Creature, faces: Iterable[int]
) -> AttackResult:
    """The Attack action's attack with a blade, which rolls every one of `faces`."""
    rng = ScriptedRng(faces)
    attack = Attack(hero, foe, weapon=PSYCHIC_BLADE, world=world, log=world.log)
    result = attack.execute(rng=rng)
    assert rng.exhausted
    return result


def take(
    world: World,
    hero: Creature,
    feature: type[Feature],
    faces: Iterable[int] = (),
    *,
    target: str | None = None,
    **chosen: str,
) -> bool:
    """Have a policy take the one Command of `feature` with `chosen`, on what is left
    of the turn's budget and with every one of `faces`; whether it could."""
    (action,) = feature.COMMANDS
    row = Entry(action, target=target, with_=tuple(chosen.items()), move="hold")
    policy = Apl([row], actions=[action], params={action: feature.PARAMS})
    command = policy.bind(hero, world).choose(hero, offers(world, hero))
    if command is None:
        return False
    rng = ScriptedRng(faces)
    command.execute(rng=rng)
    assert rng.exhausted
    return True
