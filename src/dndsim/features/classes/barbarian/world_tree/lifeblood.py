"""What Vitality of the Tree leaves on the creature it chooses (XPHB 56)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import TempHpContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Lifeblood"]


class Lifeblood(Effect):
    """Marks its owner's temporary hit points as Life-Giving Force's, until
    others replace them."""

    __slots__ = ("creature",)

    ID = "barbarian.world_tree.lifeblood"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 56",
        "If any of these Temporary Hit Points remain when your Rage ends, they vanish.",
    )

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.creature = owner

    @hook("on_temp_hp_gained")
    def replaced(self, ctx: TempHpContext) -> R:
        """Ends: a larger pool stands in the place of this one."""
        self.creature.effects.remove(self)
        return R.APPLIED

    def vanish(self) -> None:
        """Take what remains of them, if they are still what its owner has."""
        if any(held is self for held in self.creature.effects):
            self.creature.temp_hp = 0
            self.creature.effects.remove(self)
