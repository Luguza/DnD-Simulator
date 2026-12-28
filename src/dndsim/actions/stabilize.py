"""Stabilising a dying creature with a Wisdom (Medicine) check (XPHB,
"Dropping to 0 Hit Points" -> Stabilizing a Character)."""

from typing import ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.geometry import in_reach
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.dying import dying, stabilize
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["REACH_FT", "Stabilize"]

REACH_FT: Final = 5
"""How close the helper must stand (`docs/decisions.md` § w2b)."""


class Stabilize(Action[bool]):
    """ "You can take the Help action to try to stabilize a creature with 0 Hit
    Points, which requires a successful DC 10 Wisdom (Medicine) check."

    The check is `engine/dying.py`'s `stabilize()`; `execute()` returns
    whether it succeeded.
    """

    __slots__ = ("target",)

    ID: ClassVar[str] = "stabilize"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    REFUSED: ClassVar[bool] = False
    KIND: ClassVar[ActionKind | None] = ActionKind.HELP

    def __init__(self, actor: Creature, target: Creature) -> None:
        super().__init__(actor)
        self.target = target

    def _permits(self) -> bool:
        actor, target = self.actor, self.target
        return dying(target) and in_reach(
            actor.position,
            target.position,
            REACH_FT,
            origin_size=actor.size,
            destination_size=target.size,
        )

    def _perform(self, rng: Rng) -> bool:
        return stabilize(self.actor, self.target, rng=rng)
