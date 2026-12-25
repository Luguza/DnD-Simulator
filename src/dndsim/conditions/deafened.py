"""Deafened (XPHB, Rules Glossary). See `docs/decisions.md` § w1h."""

from dndsim.conditions.base import Condition
from dndsim.hooks.contexts import CheckResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules import enums

__all__ = ["Deafened"]


class Deafened(Condition):
    """You cannot hear."""

    __slots__ = ()

    CONDITION = enums.Condition.DEAFENED

    @hook("on_check_resolved", phase=Phase.EARLY)
    def checks_that_require_hearing(self, ctx: CheckResolvedContext) -> R:
        """Imposes "You can't hear and automatically fail any ability check that
        requires hearing"."""
        if ctx.requires is not enums.Sense.HEARING:
            return R.SKIPPED
        ctx.fail(self.name)
        return R.APPLIED
