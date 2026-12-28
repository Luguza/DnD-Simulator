"""`Action` — the Command a turn is made of: asked first, then carried out.

`is_legal()` reads and spends nothing; `execute()` spends the action's cost
and does it. A `Rider` adds to a Command by its id. `docs/decisions.md` § w2b,
§ w3u; DESIGN.md § The APL.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from typing import Any, ClassVar, Final, Generic, TypeVar

from dndsim.core.errors import EngineAssemblyError
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.observers import action_refused, action_taken
from dndsim.hooks.contexts import NO_CHOICES, Referee
from dndsim.hooks.definitions import ON_ACTION
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["LINEAGE", "Action", "Rider", "legal"]

_Result = TypeVar("_Result")
_Folded = TypeVar("_Folded")


LINEAGE: Final[dict[str, frozenset[str]]] = {}
"""Each Command id defined so far, with the ids of the Commands it subclasses."""


class Action(ABC, Generic[_Result]):
    """One thing `actor` could do now, bound to its arguments; `execute()`
    returns a `_Result`.

    `COST` is the economy slot it spends, or `None` for what is free — the
    object interaction a turn carries (`docs/decisions.md` § w2b). The same
    Command at another cost is a subclass with its own `ID` and `COST`, which
    what rides the parent rides too.
    """

    __slots__ = ("_done", "actor", "attack_action", "choices")

    ID: ClassVar[str]
    """The action's id, as an APL entry names it."""

    COST: ClassVar[ActionCost | None]

    KIND: ClassVar[ActionKind | None] = None
    """Which of the game's actions it is, `None` for one of its own. An attack
    at any cost but an Action is no Attack action, and has none."""

    ATTACKS: ClassVar[int] = 0
    """How many attacks of the Attack action it is, or takes the place of: it
    spends those, and `COST`, an Action, only when that action is not taken
    yet. 0 for a Command at any other cost."""

    REFUSED: ClassVar[Any] = None
    """What `execute()` returns when a handler refuses the action: a
    `_Result`."""

    ONCE_PER_ATTACK_ACTION: ClassVar[bool] = False
    """Whether one Attack action, or one Command others are folded into, may
    hold it only once ("you can replace one of the attacks")."""

    IDS: ClassVar[frozenset[str]] = frozenset()
    """Its `ID` and those of the Commands it subclasses."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if getattr(cls, "COST", None) is not ActionCost.ACTION:
            cls.ATTACKS = 0
            if cls.KIND is ActionKind.ATTACK:
                cls.KIND = None
        own = cls.__dict__.get("ID")
        if own is not None:
            cls.IDS = frozenset().union(
                {own}, *(getattr(base, "IDS", ()) for base in cls.__bases__)
            )
            LINEAGE[own] = LINEAGE.get(own, frozenset()) | cls.IDS

    def __init__(self, actor: Creature) -> None:
        self.actor = actor
        self.choices: Mapping[str, Any] = NO_CHOICES
        """The `with:` parameters the policy took it with, by name."""
        self.attack_action = self.ATTACKS > 0
        """Whether it is part of the Attack action; folded, as its host is. A
        Command that is part of it at another cost sets it."""
        # What the action it is part of has done that it may do only once.
        self._done: set[str] | None = None

    def affordable(self) -> bool:
        """Whether the actor can pay for this Command now."""
        economy = self.actor.economy
        if self.ATTACKS:
            return economy.can_attack(self.ATTACKS, once=self._once())
        cost = self.COST
        return cost is None or economy.can_spend(cost, self.KIND)

    def is_legal(self) -> bool:
        """Whether `execute()` would go ahead now. Changes nothing.

        Asks that the actor is up, alive and not Incapacitated — a free
        Command included — and can pay for it, then the action's own
        `_permits()`.
        """
        actor = self.actor
        return _able(actor) and self.affordable() and self._permits()

    def execute(self, *, rng: Rng) -> _Result:
        """Pay for the action and carry it out, between `on_action`, which may
        refuse it once it is paid for, and `on_action_taken`.

        Returns `REFUSED` for one refused, or no longer possible after what an
        `on_action` handler did. Raises `ValueError` when `is_legal()` would
        have said no.
        """
        if not self.is_legal():
            raise ValueError(
                f"{self.actor.name} cannot take {self.ID} now; is_legal() "
                "answers before anything is spent"
            )
        actor, cost = self.actor, self.COST
        economy = actor.economy
        if self.ATTACKS:
            # The Attack action begins with its first attack and is over with
            # its last (`docs/decisions.md` § w3w).
            actions = economy.actions
            done = self._done = economy.attack(self.ATTACKS, once=self._once())
            if economy.actions < actions and self._refused(cost):
                economy.call_off(done)
                refused: _Result = self.REFUSED
                return refused
            result = self._perform(rng)
            if not economy.underway(done):
                action_taken(actor, self.ID, self.KIND, cost)
            return result
        self._done = None
        if cost is None:
            return self._perform(rng)
        economy.spend(cost, self.KIND)
        if self._refused(cost):
            refused = self.REFUSED
            return refused
        result = self._perform(rng)
        action_taken(actor, self.ID, self.KIND, cost)
        return result

    def _refused(self, cost: ActionCost | None) -> bool:
        """Announce the action about to be taken, and return whether a handler
        refused it or made it impossible."""
        actor = self.actor
        if not actor.dispatcher.handlers(ON_ACTION):
            return False
        return action_refused(actor, self.ID, self.KIND, cost) or not (
            _able(actor) and self._permits()
        )

    def _once(self) -> tuple[str, ...]:
        """What it does that the action it is part of may do only once."""
        return (self.ID,) if self.ONCE_PER_ATTACK_ACTION else ()

    def fold(self, command: "Action[_Folded]", *, rng: Rng) -> "_Folded | None":
        """Carry `command` out as part of this one, at no cost of its own, or
        do nothing and return `None` when it cannot be done now, a handler
        refuses it, or this one's action may not do it again. Another
        creature's is part of nothing of this one's."""
        done: set[str] = set()
        attack_action = False
        if command.actor is self.actor:
            attack_action = self.attack_action
            if self._done is None:
                self._done = set(self._once())
            done = self._done
        once = command._once()
        was = command.attack_action
        command.attack_action = attack_action
        if not (done.isdisjoint(once) and _able(command.actor) and command._permits()):
            command.attack_action = was
            return None
        # A Dash folded in is a Dash taken; an attack is no action of its own.
        kind = command.KIND
        taken = kind is not None and kind is not ActionKind.ATTACK
        if taken and command._refused(None):
            command.attack_action = was
            return None
        done.update(once)
        command._done = done
        result = command._perform(rng)
        command._done, command.attack_action = None, was
        if taken:
            action_taken(command.actor, command.ID, kind, None)
        return result

    def take_riders(self, rng: Rng) -> None:
        """Let everything on the actor that rides this Command add to it, in
        attachment order, as one event. For `_perform()` to call at the moment
        a rider's rule names; raises `EngineAssemblyError` for a ridden Command
        of a creature in no encounter."""
        actor = self.actor
        dispatcher = actor.dispatcher
        riders = [
            source
            for source in dispatcher.sources()
            if isinstance(source, Rider) and not self.IDS.isdisjoint(source.RIDES)
        ]
        if not riders:
            return
        referee = dispatcher.referee
        if referee is None:
            raise EngineAssemblyError(
                f"{self.ID} is ridden by {riders} on a creature in no encounter; "
                "the World it is seated in is what a rider asks"
            )
        with one_event(actor):
            for rider in riders:
                rider.ride(self, referee, rng)

    @abstractmethod
    def _permits(self) -> bool:
        """What this action alone asks of the moment. Must change nothing."""

    @abstractmethod
    def _perform(self, rng: Rng) -> _Result:
        """Do it, the cost already paid."""

    def __repr__(self) -> str:
        return f"<{self.ID} by {self.actor.name}>"


class Rider(HookSource):
    """What adds to Commands another source offers, named by their ids."""

    __slots__ = ()

    RIDES: ClassVar[tuple[str, ...]] = ()
    """The ids of the Commands it adds to."""

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        """Add to `command`, which its owner is carrying out: change the owner,
        `command.fold()` another Command into it, or `referee.ask()` for a
        follow-up. `command.choices` holds what the policy chose."""
        raise NotImplementedError(f"{self!r} rides {self.RIDES} and adds nothing")


def _able(actor: Creature) -> bool:
    return not (actor.dead or actor.is_down or actor.incapacitated)


def legal(actor: Creature, commands: Iterable[Action[Any]]) -> list[Action[Any]]:
    """Those of `commands`, each `actor`'s, whose `is_legal()` is true, in
    their order, with `Action.is_legal()`'s actor half asked once and each
    cost's affordability once. A Command that overrides `is_legal()` is asked
    it. Changes nothing."""
    able = not (actor.dead or actor.is_down or actor.incapacitated)
    economy = actor.economy
    plain = economy.plain
    affordable: dict[ActionCost, bool] = {}
    found: list[Action[Any]] = []
    for command in commands:
        # Trap: a copy of `is_legal()`'s first half;
        # `test_legal_is_exactly_is_legal` holds the two equal.
        kind = type(command)
        if kind.is_legal is not _IS_LEGAL:
            if command.is_legal():
                found.append(command)
            continue
        if not able:
            continue
        cost = kind.COST
        if cost is not None:
            if plain and kind.ATTACKS < 2:
                payable = affordable.get(cost)
                if payable is None:
                    payable = affordable[cost] = economy.can_spend(cost)
            else:
                payable = command.affordable()
            if not payable:
                continue
        if command._permits():
            found.append(command)
    return found


_IS_LEGAL = Action.is_legal
