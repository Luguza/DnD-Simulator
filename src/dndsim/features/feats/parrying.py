"""What Defensive Duelist's Parry leaves on its owner (XPHB 203)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Parrying"]


class Parrying(Effect):
    """A bonus to AC against melee attacks."""

    __slots__ = ("bonus",)

    ID = "feat.parrying"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 203",
        "You gain this bonus to your AC against melee attacks until the start of your "
        "next turn.",
    )

    def __init__(self, owner: Creature, *, duration: Duration, bonus: int) -> None:
        super().__init__(owner, duration=duration)
        self.bonus = bonus

    @hook("on_incoming_attack_declared")
    def guard(self, ctx: AttackDeclaredContext) -> R:
        """Adds it."""
        if ctx.ranged:
            return R.SKIPPED
        ctx.ac_bonus.add(flat=self.bonus)
        return R.APPLIED
