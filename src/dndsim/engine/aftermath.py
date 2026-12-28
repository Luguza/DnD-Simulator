"""`Aftermath` — what an encounter's handlers asked for, kept until the event
they asked it in is over.

An event is whatever runs between `begin()` and `end()`. Events nest, and what
is asked in any of them waits for the outermost to end; then every follow-up is
resolved once, in the order asked, and one asked while they resolve joins the
end of the queue. `docs/decisions.md` § w3t.
"""

from collections import deque
from types import TracebackType
from typing import TYPE_CHECKING, Final

from dndsim.core.dice import Dice
from dndsim.core.errors import EngineAssemblyError, FeatureContractError
from dndsim.core.rng import Rng
from dndsim.hooks.contexts import FollowUp

if TYPE_CHECKING:
    from dndsim.engine.world import World

__all__ = ["HANDLER_ROLL", "MAX_FOLLOW_UPS", "Aftermath"]

HANDLER_ROLL: Final = "handler_roll"
"""`(HANDLER_ROLL, source, dice, total)`, at `FULL`: a die a handler asked for
and read."""

MAX_FOLLOW_UPS: Final = 100
"""How many follow-ups one event may lead to before the engine calls it a
cycle."""


class Aftermath:
    """One encounter's queue of follow-ups, and the dice its handlers read.

    `rng` is the encounter's generator, `None` until it has one. Usable as a
    context manager: `with aftermath:` is one event.
    """

    __slots__ = ("_asked", "_depth", "_world", "rng")

    def __init__(self, world: "World", rng: Rng | None) -> None:
        self._world = world
        self.rng = rng
        self._asked: deque[tuple[str, FollowUp]] = deque()
        self._depth = 0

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
