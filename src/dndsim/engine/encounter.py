"""`Encounter` — initiative, the round loop, and who joins and leaves.

The order is never stored: each turn goes to the creature whose key is the
least one greater than the last to act this round, so a creature joining
mid-round acts this round if its place is still ahead, and one leaving is
simply never found again (`docs/decisions.md` § w2c; DESIGN.md § Initiative is
a key, not an index).
"""

from collections.abc import Collection, Mapping
from typing import Final, NamedTuple

from dndsim.core.errors import EngineAssemblyError
from dndsim.core.rng import Rng
from dndsim.core.timeline import InitiativeKey
from dndsim.creatures.creature import UNSEATED, Creature
from dndsim.engine.d20 import settle
from dndsim.engine.query import standing_sides
from dndsim.engine.turn import Policy, roll_initiative, take_turn
from dndsim.engine.world import World
from dndsim.hooks.contexts import Context, EncounterContext, RoundContext
from dndsim.hooks.definitions import (
    ON_ENCOUNTER_END,
    ON_ENCOUNTER_START,
    ON_ROUND_END,
    ON_ROUND_START,
)
from dndsim.hooks.registry import HookSpec

__all__ = [
    "DEFAULT_MAX_ROUNDS",
    "ROUND_END",
    "ROUND_START",
    "Encounter",
    "EncounterResult",
    "TurnTaken",
]

ROUND_START: Final = "round_start"
"""`(ROUND_START, round)`, at every level."""

ROUND_END: Final = "round_end"
"""`(ROUND_END, round)`, at every level."""

DEFAULT_MAX_ROUNDS: Final = 100
"""Where a fight nobody can finish is called off."""


class EncounterResult(NamedTuple):
    """How a fight ended: the rounds begun, and the one side left standing,
    or `None` when none or several are."""

    rounds: int
    winner: str | None


class TurnTaken(NamedTuple):
    """One turn played: its round, whose it was, and how many Commands the
    creature carried out in it."""

    round: int
    creature: Creature
    commands: int


class Encounter:
    """One fight over `world`'s roster.

    `policy` decides every turn, or is a mapping giving each creature its own
    (`docs/decisions.md` § w2g); a creature it has no entry for raises
    `EngineAssemblyError` at its first turn. The creatures in `surprised` roll
    Initiative with Disadvantage. `turns` lists every turn played, in order.
    """

    __slots__ = (
        "_placed",
        "_started",
        "max_rounds",
        "policy",
        "rng",
        "surprised",
        "turns",
        "world",
    )

    def __init__(
        self,
        world: World,
        *,
        policy: Policy | Mapping[Creature, Policy],
        rng: Rng,
        max_rounds: int = DEFAULT_MAX_ROUNDS,
        surprised: Collection[Creature] = (),
    ) -> None:
        if max_rounds < 1:
            raise ValueError(f"an encounter lasts at least one round, not {max_rounds}")
        self.world = world
        self.policy: Policy | dict[Creature, Policy] = (
            dict(policy) if isinstance(policy, Mapping) else policy
        )
        self.rng = rng
        world.aftermath.rng = rng
        self.max_rounds = max_rounds
        self.surprised = frozenset(surprised)
        self.turns: list[TurnTaken] = []
        self._started = False
        self._placed: set[Creature] = set()

    def join(
        self,
        creature: Creature,
        side: str,
        *,
        initiative: InitiativeKey | None = None,
        policy: Policy | None = None,
    ) -> None:
        """Seat `creature` on `side`. It rolls its own initiative — at once
        when the fight has begun, with everyone else otherwise — unless
        `initiative` places it, a summon's `sharing_turn()`; no other
        creature's key moves. `policy` decides its turns when the encounter
        holds one per creature. Raises `ValueError` for a key another seated
        creature holds: the order would have no place for one of the two; and,
        before the start, for `UNSEATED` or a `sharing_turn()` key, since the
        creature it was taken from has yet to roll."""
        if (
            initiative is not None
            and not self._started
            and (initiative.after or _unrolled(initiative))
        ):
            raise ValueError(
                f"{creature.name} was placed at {initiative} before the fight "
                "began, but the creature whose turn it shares has yet to roll "
                "initiative; join it once the fight has begun"
            )
        if initiative is not None and any(
            other.initiative == initiative for other in self.world
        ):
            raise ValueError(
                f"{creature.name} was placed at {initiative}, which another "
                "creature holds; a second creature sharing a turn takes "
                "sharing_turn(order) with the next order"
            )
        if policy is not None:
            if not isinstance(self.policy, dict):
                raise ValueError(
                    f"{creature.name} was given a policy of its own, but this "
                    "encounter decides every turn with one"
                )
            self.policy[creature] = policy
        self.world.seat(creature, side)
        if initiative is not None:
            creature.initiative = initiative
            self._placed.add(creature)
        elif self._started:
            with self.world.aftermath:
                creature.initiative = roll_initiative(
                    creature, rng=self.rng, surprised=creature in self.surprised
                )

    def leave(self, creature: Creature) -> None:
        """Drop `creature` from the roster; its key is left alone."""
        self.world.leave(creature)

    def run(self) -> EncounterResult:
        """Roll initiative and play rounds until at most one side is standing
        or `max_rounds` have been played."""
        if self._started:
            raise ValueError("an encounter is run once")
        self._started = True
        world = self.world
        rng = self.rng
        log = world.log
        self._everyone(ON_ENCOUNTER_START, EncounterContext(combatants=tuple(world)))
        # One event: what a handler asks for on its roll waits for the order.
        with world.aftermath:
            for creature in tuple(world):
                if creature not in self._placed:
                    creature.initiative = roll_initiative(
                        creature, rng=rng, surprised=creature in self.surprised
                    )

        number = 0
        while number < self.max_rounds and len(standing_sides(world)) > 1:
            number += 1
            if log is not None:
                log.write((ROUND_START, number))
            self._everyone(ON_ROUND_START, RoundContext(round=number))
            last: InitiativeKey | None = None
            while len(standing_sides(world)) > 1:
                actor = _next(world, last)
                if actor is None:
                    break
                last = actor.initiative
                taken = take_turn(
                    world, actor, number, policy=self._policy_of(actor), rng=rng
                )
                self.turns.append(TurnTaken(number, actor, taken))
            self._everyone(ON_ROUND_END, RoundContext(round=number))
            if log is not None:
                log.write((ROUND_END, number))

        self._everyone(ON_ENCOUNTER_END, EncounterContext(combatants=tuple(world)))
        sides = standing_sides(world)
        winner = next(iter(sides)) if len(sides) == 1 else None
        return EncounterResult(number, winner)

    def _policy_of(self, creature: Creature) -> Policy:
        policy = self.policy
        if not isinstance(policy, dict):
            return policy
        found = policy.get(creature)
        if found is None:
            raise EngineAssemblyError(
                f"{creature.name} has a turn but no policy; an encounter that "
                "holds one per creature is given one for each it seats"
            )
        return found

    def _everyone(self, spec: HookSpec, ctx: Context) -> None:
        """Dispatch a GLOBAL hook to every seated creature, in seating order."""
        everyone = tuple(self.world)
        for creature in everyone:
            creature.dispatch(spec, ctx)
        settle(
            ctx,
            f"vetoed at {spec.name}, which cannot be called off: the encounter's "
            "boundaries are positions on the clock.",
            *everyone,
        )
        ctx.close()


def _unrolled(key: InitiativeKey) -> bool:
    """Whether `key` is `UNSEATED` or a place in its summon chain."""
    return (
        key.initiative,
        key.dexterity,
        key.player_character,
        key.tiebreak,
    ) == (
        UNSEATED.initiative,
        UNSEATED.dexterity,
        UNSEATED.player_character,
        UNSEATED.tiebreak,
    )


def _next(world: World, last: InitiativeKey | None) -> Creature | None:
    """The living creature whose turn follows `last` this round, or the first
    one when `last` is `None`."""
    following: Creature | None = None
    for creature in world:
        if creature.dead:
            continue
        key = creature.initiative
        if last is not None and not key > last:
            continue
        if following is None or key < following.initiative:
            following = creature
    return following
