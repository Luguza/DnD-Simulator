"""What Steady Aim leaves on the Rogue (XPHB 129): Advantage on one attack roll,
and a Speed of 0 that outlasts it."""

from typing import ClassVar

from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Aiming", "Planted"]


class Aiming(Effect):
    """Advantage on its owner's next attack roll, which ends it."""

    __slots__ = ()

    ID = "rogue.aiming"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 129",
        "As a Bonus Action, you give yourself Advantage on your next attack roll "
        "on the current turn.",
    )

    @hook("on_declare_attack")
    def advantage(self, ctx: AttackDeclaredContext) -> R:
        """Gives the Advantage, and is used up whether or not the attack hits."""
        ctx.grant_advantage(self.name)
        self.consume()
        return R.APPLIED


class Planted(Effect):
    """Speed 0."""

    __slots__ = ()

    ID = "rogue.planted"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 129",
        "after you use it, your Speed is 0 until the end of the current turn.",
    )
    SPEED_ZERO = True
