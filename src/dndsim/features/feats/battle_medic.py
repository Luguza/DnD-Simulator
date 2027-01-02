"""`BattleMedic`, the Utilize action of Healer (XPHB 201)."""

from collections.abc import Callable
from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import HIT_POINT_DICE
from dndsim.engine.query import allies_of
from dndsim.engine.world import World
from dndsim.rules.enums import ActionCost

__all__ = ["BattleMedic"]


class BattleMedic(Action[None]):
    """Has the first creature chosen that lacks Hit Points, and has a Hit Point Die
    left, expend it, and `tend`s to it; another that does, if none chosen does."""

    __slots__ = ("tend", "world")

    ID: ClassVar[str] = "feat.healer"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION

    def __init__(
        self, actor: Creature, world: World, tend: Callable[[Creature, Rng], None]
    ) -> None:
        super().__init__(actor)
        self.world = world
        self.tend = tend

    def _patients(self) -> list[Creature]:
        """The actor and the allies within 5 feet of it that it would do good."""
        me = self.actor
        near = (me, *(a for a in allies_of(self.world, me) if me.distance_to(a) <= 5))
        return [
            one
            for one in near
            if one.hp < one.max_hp and one.resources.can_spend(HIT_POINT_DICE)
        ]

    def _permits(self) -> bool:
        return bool(self._patients())

    def _perform(self, rng: Rng) -> None:
        me, found = self.actor, self._patients()
        order = [one for one in found if one.is_down] if self.choices["down"] else []
        order += [me] if self.choices["own"] == "first" else []
        # Then whoever is left, so that the action is never spent on nobody.
        others = [one for one in found if one is not me]
        order += [*self.choices["patient"], *others, me]
        patient = next(one for one in order if one in found)
        patient.resources.spend(HIT_POINT_DICE)
        self.tend(patient, rng)
