"""`World` — every creature in one encounter, the side each fights on, the clock
their stores share, and the log the fight is written to.

Seating a creature is what hands its effect store, its resources and its
dispatcher the encounter's clock, log, roster and follow-ups
(`docs/decisions.md` § w2c, § w3t).
"""

from collections.abc import Iterator
from collections.abc import Set as AbstractSet

from dndsim.core.geometry import Cell, footprint, has_line_of_sight
from dndsim.core.log import EventLog
from dndsim.core.rng import Rng
from dndsim.core.timeline import TimeKey, TurnPhase
from dndsim.creatures.creature import UNSEATED, Creature
from dndsim.creatures.effects import Clock
from dndsim.engine.aftermath import Aftermath
from dndsim.hooks.contexts import Combatant

__all__ = ["World"]


class World:
    """The roster of one encounter, in the order creatures were seated.

    Satisfies `creatures/effects.py`'s `Roster`. `side` is any label; two
    creatures with the same one are allies. `seating` counts every `seat()`
    and `leave()`, so a reader can cache who sits where until it moves.
    `opaque` is the squares sight does not pass, none unless given. `rng` is
    the generator handlers roll on and follow-ups are resolved with.
    """

    __slots__ = (
        "_begun",
        "_seating",
        "_sides",
        "aftermath",
        "clock",
        "log",
        "opaque",
    )

    def __init__(
        self,
        *,
        log: EventLog | None = None,
        opaque: AbstractSet[Cell] = frozenset(),
        rng: Rng | None = None,
    ) -> None:
        self.clock = Clock(TimeKey(1, UNSEATED, TurnPhase.START))
        self.log = log
        self._sides: dict[Creature, str] = {}
        self._seating = 0
        self.opaque = opaque
        self.aftermath = Aftermath(self, rng)
        # Whose turn has begun at least once since they were seated.
        self._begun: set[Creature] = set()

    def seat(self, creature: Creature, side: str) -> None:
        """Put `creature` in the encounter on `side`. Raises `ValueError` for a
        creature already seated."""
        if creature in self._sides:
            raise ValueError(f"{creature.name} is already seated")
        self._sides[creature] = side
        self._seating += 1
        effects = creature.effects
        effects.join(self.clock)
        effects.roster = self
        effects.log = self.log
        effects.follow_ups = self.aftermath
        creature.dispatcher.join(
            self.aftermath, observed=self.aftermath.observed, log=self.log
        )
        creature.resources.log = self.log

    def leave(self, creature: Creature) -> None:
        """Take `creature` out of the encounter. Its `InitiativeKey` is left
        alone, so a deadline anchored to it still falls where it did."""
        del self._sides[creature]
        self._begun.discard(creature)
        self._seating += 1
        effects = creature.effects
        effects.join(Clock(self.clock.now))
        effects.roster = None
        effects.log = None
        effects.follow_ups = None
        creature.dispatcher.leave()
        creature.resources.log = None

    def __contains__(self, creature: object) -> bool:
        return creature in self._sides

    def __iter__(self) -> Iterator[Creature]:
        return iter(self._sides)

    def __len__(self) -> int:
        return len(self._sides)

    @property
    def seating(self) -> int:
        """Moved only by `seat()` and `leave()`."""
        return self._seating

    def side_of(self, creature: Creature) -> str:
        return self._sides[creature]

    def holder(self, combatant: Combatant) -> Creature | None:
        """The seated creature `combatant` is, or `None`."""
        for creature in self._sides:
            if creature is combatant:
                return creature
        return None

    def allied(self, one: Combatant, other: Combatant) -> bool | None:
        """Whether the two are on one side; `None` unless both are seated."""
        first, second = self.holder(one), self.holder(other)
        if first is None or second is None:
            return None
        return self._sides[first] == self._sides[second]

    def near(self, combatant: Combatant, distance_ft: int) -> tuple[Combatant, ...]:
        """Every other living creature seated within `distance_ft` of
        `combatant`, in seating order."""
        return tuple(
            creature
            for creature in self._sides
            if creature is not combatant
            and not creature.dead
            and creature.distance_to(combatant) <= distance_ft
        )

    def in_line_of_sight(self, one: Combatant, other: Combatant) -> bool:
        """Whether an unblocked line runs from any square `one` fills to any
        square `other` does."""
        opaque = self.opaque
        return not opaque or any(
            has_line_of_sight(origin, target, opaque=opaque)
            for origin in footprint(one.position, one.size)
            for target in footprint(other.position, other.size)
        )

    def turn_begun(self, creature: Creature) -> None:
        """Record that a turn of `creature`'s has begun."""
        self._begun.add(creature)

    def has_taken_turn(self, combatant: Combatant) -> bool:
        """Whether a turn of `combatant`'s has begun since it was seated."""
        return combatant in self._begun
