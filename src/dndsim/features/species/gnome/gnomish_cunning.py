"""Gnomish Cunning (XPHB 191)."""

from typing import Final

from dndsim.features.base import Feature
from dndsim.hooks.contexts import SavingThrowContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["GnomishCunning"]

_MENTAL: Final = frozenset({Ability.INTELLIGENCE, Ability.WISDOM, Ability.CHARISMA})


class GnomishCunning(Feature):
    """Advantage on the saves of three abilities."""

    __slots__ = ()

    ID = "species.gnome.gnomish_cunning"
    SOURCE_REF = (
        "XPHB 191",
        "You have Advantage on Intelligence, Wisdom, and Charisma saving throws.",
    )
    # No profile: `target_save` is added to every save, and is no Advantage.
    EXPECTATION = "A save of the owner's: nobody forces one in a trial"

    @hook("on_saving_throw")
    def outwit(self, ctx: SavingThrowContext) -> R:
        """Grants it."""
        if ctx.ability not in _MENTAL:
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED
