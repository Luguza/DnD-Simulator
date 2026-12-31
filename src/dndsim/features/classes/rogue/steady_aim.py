"""Steady Aim (XPHB 129)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration, TimeKey
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.rogue.aiming import Aiming, Planted
from dndsim.features.classes.rogue.assassin.infiltration_expertise import roves
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import MoveContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["SteadyAim", "TakeAim"]


class TakeAim(Action[None]):
    """The Bonus Action, legal while the actor has not moved this turn."""

    __slots__ = ("steady",)

    ID: ClassVar[str] = "rogue.steady_aim"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, steady: "SteadyAim") -> None:
        super().__init__(actor)
        self.steady = steady

    def _permits(self) -> bool:
        return self.steady.moved_on != self.actor.effects.now

    def _perform(self, rng: Rng) -> None:
        actor, rest = self.actor, Duration.until_end_of_current_turn()
        actor.effects.apply(Aiming(actor, duration=rest, charges=1))
        if not roves(actor):
            actor.effects.apply(Planted(actor, duration=rest))


class SteadyAim(Feature):
    """Offers `TakeAim`, and remembers the turn the owner last moved on."""

    __slots__ = ("moved_on",)

    ID = "rogue.steady_aim"
    CLASS = "Rogue"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (TakeAim.ID,)
    SOURCE_REF = (
        "XPHB 129",
        "As a Bonus Action, you give yourself Advantage on your next attack roll "
        "on the current turn. You can use this feature only if you haven't moved "
        "during this turn, and after you use it, your Speed is 0 until the end of "
        "the current turn.",
    )
    # "your next attack roll" is one roll; no key counts them, and a Rogue's
    # Attack action is one attack. With Roving Aim the Speed left is the owner's.
    BUFF_PROFILE = Perturbation(
        advantage=True,
        speed=lambda f: f.creature.speed_ft if roves(f.creature) else 0,
        duration=Duration.until_end_of_current_turn(),
    )
    EXPECTATION = {
        # Two d20s for one: a hit is missed only if both miss.
        "hit": lambda at: 1 - _miss(at) ** 2,
        # A Rapier's 1d8 and Dexterity on the hits gained, m - m * m of them, and
        # a second d8 on the Critical Hits gained, 39/400 for 1/20.
        "dealt": lambda at: (
            (4.5 + at.dexterity) * _miss(at) * (1 - _miss(at)) + 4.5 * 19 / 400
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.moved_on: TimeKey | None = None

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`TakeAim`."""
        return (TakeAim(self.creature, self),)

    @hook("on_move")
    def moved(self, ctx: MoveContext) -> R:
        """ "only if you haven't moved during this turn": the turn it moved on."""
        self.moved_on = self.creature.effects.now
        return R.APPLIED


def _miss(at: Any) -> float:
    """How often one d20 with Dexterity and proficiency misses."""
    return float(at.target_ac - 1 - at.dexterity - at.proficiency) / 20
