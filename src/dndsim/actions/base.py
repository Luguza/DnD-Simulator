"""`Action` — the Command a turn is made of: asked first, then carried out.

`is_legal()` reads and spends nothing; `execute()` spends the action's cost
and does it. `docs/decisions.md` § w2b; DESIGN.md § The APL.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import Any, ClassVar, Generic, Protocol, TypeVar

from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.rules.enums import ActionCost

__all__ = ["Action", "CommandSource", "legal"]

_Result = TypeVar("_Result")


class Action(ABC, Generic[_Result]):
    """One thing `actor` could do now, bound to its arguments; `execute()`
    returns a `_Result`.

    `COST` is the economy slot it spends, or `None` for what is free — the
    object interaction a turn carries (`docs/decisions.md` § w2b).
    """

    __slots__ = ("actor",)

    ID: ClassVar[str]
    """The action's id, as an APL entry names it."""

    COST: ClassVar[ActionCost | None]

    def __init__(self, actor: Creature) -> None:
        self.actor = actor

    def is_legal(self) -> bool:
        """Whether `execute()` would go ahead now. Changes nothing.

        Asks that the actor is up, alive and not Incapacitated — a free
        Command included — and can pay `COST`, then the action's own
        `_permits()`.
        """
        actor = self.actor
        if actor.dead or actor.is_down or actor.incapacitated:
            return False
        cost = self.COST
        if cost is not None and not actor.economy.can_spend(cost):
            return False
        return self._permits()

    def execute(self, *, rng: Rng) -> _Result:
        """Spend `COST` and carry the action out.

        Raises `ValueError` when `is_legal()` would have said no.
        """
        if not self.is_legal():
            raise ValueError(
                f"{self.actor.name} cannot take {self.ID} now; is_legal() "
                "answers before anything is spent"
            )
        cost = self.COST
        if cost is not None:
            self.actor.economy.spend(cost)
        return self._perform(rng)

    @abstractmethod
    def _permits(self) -> bool:
        """What this action alone asks of the moment. Must change nothing."""

    @abstractmethod
    def _perform(self, rng: Rng) -> _Result:
        """Do it, the cost already paid."""

    def __repr__(self) -> str:
        return f"<{self.ID} by {self.actor.name}>"


class CommandSource(Protocol):
    """What offers a creature Commands beside those in `actions/`."""

    def commands(self, world: World) -> Iterable["Action[Any]"]:
        """The Commands on offer now in `world`, legal or not."""
        ...


def legal(actor: Creature, commands: Iterable[Action[Any]]) -> list[Action[Any]]:
    """Those of `commands`, each `actor`'s, whose `is_legal()` is true, in
    their order, with `Action.is_legal()`'s actor half asked once and each
    cost's affordability once. A Command that overrides `is_legal()` is asked
    it. Changes nothing."""
    able = not (actor.dead or actor.is_down or actor.incapacitated)
    economy = actor.economy
    affordable: dict[ActionCost, bool] = {}
    found: list[Action[Any]] = []
    for command in commands:
        # Trap: a copy of `is_legal()`'s first half;
        # `test_legal_is_exactly_is_legal` holds the two equal.
        if type(command).is_legal is not _IS_LEGAL:
            if command.is_legal():
                found.append(command)
            continue
        if not able:
            continue
        cost = command.COST
        if cost is not None:
            payable = affordable.get(cost)
            if payable is None:
                payable = affordable[cost] = economy.can_spend(cost)
            if not payable:
                continue
        if command._permits():
            found.append(command)
    return found


_IS_LEGAL = Action.is_legal
