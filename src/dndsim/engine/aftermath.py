"""`Aftermath` — what an encounter's handlers asked for, kept until the event
they asked it in is over.

An event is whatever runs between `begin()` and `end()`. Events nest, and what
is asked in any of them waits for the outermost to end; then every follow-up is
resolved once, in the order asked, and one asked while they resolve joins the
end of the queue, except on a granted walk, where what an event on the way
starts is resolved as that event ends (`walking()`). It also answers what a
handler or an event asks of the whole encounter: a saving throw rolled now,
whether an action is allowed, and who observes. `docs/decisions.md` § w3t,
§ w3w, § w4k.
"""

from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from operator import attrgetter
from types import TracebackType
from typing import TYPE_CHECKING, Final

from dndsim.core.dice import Dice
from dndsim.core.errors import EngineAssemblyError, FeatureContractError
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.observers import action_refused, action_taken
from dndsim.hooks.contexts import Against, Combatant, FollowUp
from dndsim.hooks.registry import HookSpec
from dndsim.rules.enums import Ability, ActionCost, SaveOutcome

if TYPE_CHECKING:
    from dndsim.engine.world import World

__all__ = ["HANDLER_ROLL", "MAX_FOLLOW_UPS", "MAX_WALKS", "Aftermath"]

HANDLER_ROLL: Final = "handler_roll"
"""`(HANDLER_ROLL, source, dice, total)`, at `FULL`: a die a handler asked for
and read."""

_INITIATIVE: Final = attrgetter("initiative")

MAX_FOLLOW_UPS: Final = 100
"""How many follow-ups one event, or one on a granted walk, may lead to
before the engine calls it a cycle."""

MAX_WALKS: Final = 10
"""How many granted walks may be under way inside one another before the engine
calls it a cycle."""


class Aftermath:
    """One encounter's queue of follow-ups, and the dice its handlers read.

    `rng` is the encounter's generator, `None` until it has one. Usable as a
    context manager: `with aftermath:` is one event.
    """

    __slots__ = ("_asked", "_depth", "_walks", "_world", "changes", "observed", "rng")

    observed: dict[HookSpec, int]
    """How many seated creatures listen to each observed hook, by hook; one
    nobody listens to is absent. Kept by their dispatchers."""

    def __init__(self, world: "World", rng: Rng | None) -> None:
        self._world = world
        self.rng = rng
        self._asked: deque[tuple[str, FollowUp]] = deque()
        self._depth = 0
        self._walks = 0
        self.changes = 0
        self.observed = {}

    def begin(self) -> None:
        """Open an event: what is asked from here on waits for its `end()`."""
        self._depth += 1

    def end(self) -> None:
        """Close the event `begin()` opened, and resolve what was asked when it
        was the outermost."""
        self._depth -= 1
        if self._asked and not self._depth:
            self._drain()

    def settle(self) -> None:
        """Resolve everything asked, unless an event is still open."""
        if self._asked and not self._depth:
            self._drain()

    def __enter__(self) -> None:
        self.begin()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if exc_type is None:
            self.end()
        else:
            self._depth -= 1
            if not self._depth:
                self._asked.clear()

    def ask(self, source: str, request: FollowUp) -> None:
        """Queue `request`, which `source` asked for."""
        self._asked.append((source, request))

    def roll(self, source: str, dice: Dice) -> int:
        """Throw `dice` for `source`, which reads the total."""
        total = dice.roll(self.generator())
        log = self._world.log
        if log is not None and log.full:
            log.write((HANDLER_ROLL, source, str(dice), total))
        return total

    def save(
        self,
        source: str,
        creature: Combatant,
        ability: Ability,
        *,
        dc: int,
        by: Combatant | None,
        against: Against,
    ) -> bool:
        """Roll the saving throw `source` waits on, and return whether it
        succeeded. What is asked for in it waits for the event around it."""
        # Imported here for the reason `_drain()` gives.
        from dndsim.engine.saves import force_save, saving_throw

        saver = self._seated(source, creature)
        imposer = None if by is None else self._seated(source, by)
        rng, log = self.generator(), self._world.log
        with self._inside():
            if imposer is None:
                result = saving_throw(
                    saver, ability=ability, dc=dc, rng=rng, against=against, log=log
                )
            else:
                (result,) = force_save(
                    imposer,
                    (saver,),
                    ability=ability,
                    dc=dc,
                    rng=rng,
                    against=against,
                    log=log,
                )
        return result.outcome is SaveOutcome.SUCCESS

    def may_act(self, creature: Combatant, action: str, cost: ActionCost) -> bool:
        """Whether nothing on `creature` refuses it `action`, which one of its
        handlers would take."""
        owner = self._seated(action, creature)
        with self._inside():
            return not action_refused(owner, action, None, cost)

    def acted(self, creature: Combatant, action: str, cost: ActionCost) -> None:
        """Announce that one of `creature`'s handlers took `action`."""
        owner = self._seated(action, creature)
        with self._inside():
            action_taken(owner, action, None, cost)

    @contextmanager
    def _inside(self) -> Iterator[None]:
        """Hold back follow-ups while something runs inside a handler's event,
        and leave them for that event: one that is a single dispatch is in no
        bracket of its own."""
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1

    @contextmanager
    def walking(self, source: str) -> Iterator[None]:
        """Hold what is asked for already while a walk `source` granted goes
        on, and resolve what each event on the way starts as that event ends
        (`docs/decisions.md` § w4k)."""
        if self._walks == MAX_WALKS:
            raise FeatureContractError(
                f"{source} granted a walk inside {MAX_WALKS} others. Walks that "
                "start one another without end are a cycle; a feature that answers "
                "its own kind of event declares a once_per or a cost."
            )
        asked, depth = self._asked, self._depth
        self._asked, self._depth = deque(), 0
        self._walks += 1
        try:
            yield
            self.settle()
        finally:
            self._asked, self._depth = asked, depth
            self._walks -= 1

    def observers(self, spec: HookSpec) -> list[Creature]:
        """The seated creatures above 0 hit points that could answer `spec`
        now, in initiative order."""
        listening = [
            creature
            for creature in self._world
            if not creature.is_down and creature.dispatcher.responsive(spec)
        ]
        listening.sort(key=_INITIATIVE)
        return listening

    def _seated(self, source: str, combatant: Combatant) -> Creature:
        creature = self._world.holder(combatant)
        if creature is None:
            raise EngineAssemblyError(
                f"{source} names {combatant.name}, which is not in this encounter"
            )
        return creature

    def _drain(self) -> None:
        # Imported here because the resolver needs the attack and the save,
        # which need `World`, which holds one of these.
        from dndsim.engine.follow_ups import resolve_follow_up

        asked = self._asked
        resolved = 0
        # Open for the whole drain, so that a follow-up's own events do not
        # drain what is behind it in the queue.
        self._depth += 1
        try:
            while asked:
                source, request = asked.popleft()
                if resolved == MAX_FOLLOW_UPS:
                    raise FeatureContractError(
                        f"{source} asked for a {type(request).__name__} as follow-up "
                        f"number {MAX_FOLLOW_UPS + 1} of one event. Follow-ups that "
                        "start one another without end are a cycle; a feature that "
                        "answers its own kind of event declares a once_per or a cost."
                    )
                resolved += 1
                log = self._world.log
                if log is None or not log.full:
                    resolve_follow_up(self._world, source, request)
                else:
                    with log.attributed(source):
                        resolve_follow_up(self._world, source, request)
        finally:
            self._depth -= 1
            asked.clear()

    def generator(self) -> Rng:
        """`rng`, or `EngineAssemblyError` when the encounter has none."""
        rng = self.rng
        if rng is None:
            raise EngineAssemblyError(
                "a handler asked for a die or a follow-up in an encounter with no "
                "generator. `Encounter` gives its world one; a world used without "
                "one is given it as World(rng=...)."
            )
        return rng
