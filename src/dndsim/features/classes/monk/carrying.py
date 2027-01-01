"""`Carrying`, what Heightened Focus adds to Step of the Wind (XPHB 103)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.classes.barbarian.world_tree.entwined import space_beside
from dndsim.hooks.contexts import MoveContext, Teleport
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import SIZE_ORDER
from dndsim.rules.enums import Condition, Size

__all__ = ["Carrying", "can_carry"]


class Carrying(Effect):
    """Puts `other` down beside its owner after each of the owner's moves, until the
    end of the turn."""

    __slots__ = ("creature", "other")

    ID = "monk.carrying"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 103",
        "You move the creature with you until the end of your turn. The creature's "
        "movement doesn't provoke Opportunity Attacks.",
    )

    def __init__(self, owner: Creature, other: Creature) -> None:
        super().__init__(owner, duration=Duration.until_end_of_current_turn())
        self.creature = owner
        self.other = other

    @hook("on_move")
    def along(self, ctx: MoveContext) -> R:
        """Brings it along, unless it is still within 5 feet."""
        me, other = self.creature, self.other
        if me.distance_to(other) <= 5:
            return R.SKIPPED
        ctx.follow_up(Teleport(other, space_beside(me, other)))
        return R.APPLIED


def can_carry(me: Creature, other: Creature) -> bool:
    """Whether `other` is within 5 feet, Large or smaller, and willing, as an ally is
    that is not Unconscious."""
    return (
        other.is_ally_of(me)
        and not other.dead
        and not other.has_condition(Condition.UNCONSCIOUS)
        and SIZE_ORDER[other.size] <= SIZE_ORDER[Size.LARGE]
        and me.distance_to(other) <= 5
    )
