"""`MendingTouch`, the Magic action of Healing Hands (XPHB 186)."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.healing import heal
from dndsim.engine.query import allies_of
from dndsim.engine.world import World
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["MendingTouch"]


class MendingTouch(Action[None]):
    """Heals the first creature chosen that lacks Hit Points. The use is kept when
    nobody chosen does."""

    __slots__ = ("world",)

    ID: ClassVar[str] = "species.aasimar.healing_hands"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.MAGIC

    def __init__(self, actor: Creature, world: World) -> None:
        super().__init__(actor)
        self.world = world

    def _hurt(self) -> list[Creature]:
        """The actor and the allies within its touch that are not at full Hit
        Points."""
        me = self.actor
        near = (me, *(a for a in allies_of(self.world, me) if me.distance_to(a) <= 5))
        return [one for one in near if one.hp < one.max_hp]

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID) and bool(self._hurt())

    def _perform(self, rng: Rng) -> None:
        me, own, hurt = self.actor, self.choices["own"], self._hurt()
        order = list(self.choices["patient"])
        if own != "never":
            order.insert(0 if own == "first" else len(order), me)
        if self.choices["down"]:
            order[:0] = [one for one in hurt if one.is_down]
        patient = next((one for one in order if one in hurt), None)
        if patient is not None:
            me.resources.spend(self.ID)
            heal(patient, rng=rng, dice=Dice(me.proficiency_bonus, 4), healer=me)
