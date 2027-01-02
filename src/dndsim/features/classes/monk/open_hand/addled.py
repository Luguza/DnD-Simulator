"""`Addled`, what Open Hand Technique's Addle leaves (XPHB 107)."""

from typing import ClassVar

from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase

__all__ = ["Addled"]


class Addled(Effect):
    """Keeps its owner from making Opportunity Attacks."""

    __slots__ = ()

    ID = "monk.open_hand.addled"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 107",
        "Addle. The target can't make Opportunity Attacks until the start of its next "
        "turn.",
    )

    @hook("on_leave_reach", phase=Phase.EARLY)
    def no_opportunity(self, ctx: LeaveReachContext) -> R:
        """Calls its own off; each watcher is offered its own."""
        ctx.veto(self.name)
        return R.APPLIED
