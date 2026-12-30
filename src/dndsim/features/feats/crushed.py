"""What Crusher's Enhanced Critical leaves on a creature (XPHB 203)."""

from typing import ClassVar

from dndsim.creatures.effects import Effect, Stacking
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Crushed"]


class Crushed(Effect):
    """Advantage on every attack roll against its owner. One for each
    `caster`, whose next turn ends it."""

    __slots__ = ()

    ID = "feat.crushed"
    STACKING = Stacking.UNIQUE_PER_SOURCE
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 203",
        "attack rolls against that creature have Advantage until the start of your "
        "next turn.",
    )

    @hook("on_incoming_attack_declared")
    def advantage(self, ctx: AttackDeclaredContext) -> R:
        """Gives it."""
        ctx.grant_advantage(self.name)
        return R.APPLIED
