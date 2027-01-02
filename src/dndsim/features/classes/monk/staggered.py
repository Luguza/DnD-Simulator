"""What a Stunning Strike leaves on a target that saved (XPHB 103): half its Speed,
and Advantage for one attack against it, which may be over sooner."""

from typing import ClassVar

from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Exposed", "Staggered"]


class Staggered(Effect):
    """Half its owner's Speed."""

    __slots__ = ()

    ID = "monk.staggered"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 103",
        "On a successful save, the target's Speed is halved until the start of your "
        "next turn, and the next attack roll made against the target before then has "
        "Advantage.",
    )
    SPEED_HALVED = True


class Exposed(Effect):
    """Advantage for the next attack roll against its owner, which ends it."""

    __slots__ = ()

    ID = "monk.exposed"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 103",
        "On a successful save, the target's Speed is halved until the start of your "
        "next turn, and the next attack roll made against the target before then has "
        "Advantage.",
    )

    @hook("on_incoming_attack_declared")
    def next_attack(self, ctx: AttackDeclaredContext) -> R:
        """Gives the Advantage, and is used up whether or not the attack hits."""
        ctx.grant_advantage(self.name)
        self.consume()
        return R.APPLIED
