"""Sources made of plain functions, and a fight with onlookers, for the
contract tests of `w3w`.

Creatures are `interaction_fixtures.creature()`: level 5 (+3 proficiency), AC 15,
60 hit points, 10 in every score but the hero's Strength, 16. The hero's
greatsword is at +6, so `HIT` is 16 against 15 for 3 + 4 + 3 = 10 Slashing and a
natural 3 is 9, a miss.
"""

from collections.abc import Callable, Mapping
from typing import Any, Final, TypeVar

from dndsim.core.geometry import Cell
from dndsim.core.log import EventLog, LogLevel
from dndsim.core.rng import Rng, ScriptedRng
from dndsim.core.timeline import InitiativeKey, Reset
from dndsim.creatures.creature import Creature
from dndsim.engine.attack import AttackResult, resolve_attack
from dndsim.engine.world import World
from dndsim.hooks import contexts
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase, hook_named
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost
from interaction_fixtures import creature
from weapon_fixtures import GREATSWORD

HP: Final = 60
HIT: Final = (10, 3, 4)
MISS: Final = (3,)

Act = Callable[[Any], object]
"""What a handler does with its context: `R.SKIPPED` for nothing, any other
return for `R.APPLIED`."""

_S = TypeVar("_S", bound=HookSource)


def kind(
    base: type[_S],
    name: str,
    acts: Mapping[str, Act],
    *,
    phase: Phase = Phase.NORMAL,
    costs: ActionCost | None = None,
    gate: str | None = None,
    once_per: Reset | None = None,
    radius_ft: int | None = None,
) -> type[_S]:
    """A `base` whose handler of each hook in `acts` runs the function there."""

    def handler(event: str, act: Act) -> Callable[..., R]:
        def answer(self: HookSource, ctx: Any) -> R:
            return R.SKIPPED if act(ctx) is R.SKIPPED else R.APPLIED

        answer.__annotations__ = {
            "ctx": getattr(contexts, hook_named(event).context),
            "return": R,
        }
        return hook(event, phase=phase, costs=costs, gate=gate, once_per=once_per)(
            answer
        )

    body: dict[str, Any] = {"__slots__": (), "ID": name}
    body.update({f"answer_{event}": handler(event, act) for event, act in acts.items()})
    if radius_ft is not None:
        body["radius_ft"] = property(lambda self: radius_ft)
    made: type[_S] = type("Probe", (base,), body)
    return made


def listen(
    owner: Creature,
    event: str,
    act: Act,
    *,
    name: str = "test.listens",
    phase: Phase = Phase.NORMAL,
    costs: ActionCost | None = None,
    gate: str | None = None,
    once_per: Reset | None = None,
    radius_ft: int | None = None,
) -> HookSource:
    """Attach to `owner` a source that runs `act` at `event`, and return it."""
    source = kind(
        HookSource,
        name,
        {event: act},
        phase=phase,
        costs=costs,
        gate=gate,
        once_per=once_per,
        radius_ft=radius_ft,
    )(owner)
    owner.attach(source)
    return source


def ask(*requests: contexts.FollowUp) -> Act:
    """Asks for `requests`, in order."""

    def act(ctx: contexts.Context) -> None:
        for request in requests:
            ctx.follow_up(request)

    return act


def skip(ctx: contexts.Context) -> R:
    return R.SKIPPED


def seat_at(creature: Creature, initiative: int) -> Creature:
    """`creature`, placed in the order at `initiative`."""
    creature.initiative = InitiativeKey(
        initiative=initiative, dexterity=10, player_character=False, tiebreak=0.0
    )
    return creature


class Fight:
    """The hero (initiative 20) beside the foe (15), and two onlookers: the near
    (10), on the hero's side, and the far (5), on the foe's; seated in another
    order than they act in."""

    def __init__(
        self,
        *faces: int,
        foe_hp: int = HP,
        foe_is_pc: bool = False,
        level: LogLevel = LogLevel.FULL,
    ) -> None:
        self.rng = ScriptedRng(faces)
        self.log = EventLog(level)
        self.world = World(log=self.log, rng=self.rng)
        self.hero = seat_at(creature("hero", strength=16, weapon=GREATSWORD), 20)
        self.foe = seat_at(
            creature("foe", cell=1, hp=foe_hp, player_character=foe_is_pc), 15
        )
        self.near = seat_at(creature("near", cell=10), 10)
        self.far = seat_at(creature("far", cell=20), 5)
        self.world.seat(self.far, "monsters")
        self.world.seat(self.foe, "monsters")
        self.world.seat(self.hero, "heroes")
        self.world.seat(self.near, "heroes")

    @property
    def everyone(self) -> tuple[Creature, ...]:
        """In initiative order."""
        return (self.hero, self.foe, self.near, self.far)

    def swing(self, **kwargs: Any) -> AttackResult:
        """The hero attacks the foe."""
        return resolve_attack(
            self.hero,
            self.foe,
            rng=self.rng,
            log=self.log,
            world=self.world,
            **kwargs,
        )

    def records(self, *kinds: str) -> list[tuple[object, ...]]:
        return [record for record in self.log if record[0] in kinds]


def ready(*creatures: Creature) -> None:
    """Begin each one's turn, as its economy sees it."""
    for one in creatures:
        one.economy.turn_started(one.pace_ft)


def line(rng: Rng | None, *creatures: Creature) -> World:
    """A world with the first creature on one side and every other on another,
    acting in the order given."""
    world = World(log=EventLog(), rng=rng)
    for index, one in enumerate(creatures):
        seat_at(one, 20 - index)
        world.seat(one, "monsters" if index else "heroes")
    return world


def cells(*xs: int) -> tuple[Cell, ...]:
    """The squares of the bottom row at `xs`."""
    return tuple(Cell(x, 0) for x in xs)
