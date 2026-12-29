"""The Withdraw effect of Cunning Strike (XPHB 129)."""

from typing import ClassVar

from dndsim.actions.disengage import Disengaged
from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.cunning_strike import CunningStrike, forgo
from dndsim.features.params import Param
from dndsim.hooks.contexts import HitContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Withdraw"]


class Withdraw(Feature):
    """One Sneak Attack die for half the owner's Speed, provoking nothing."""

    __slots__ = ()

    ID = "rogue.withdraw"
    CLASS = "Rogue"
    LEVEL = 5
    PARAMS = (Param("withdraw", "whether to add Withdraw, for 1d6", default="0"),)
    SOURCE_REF = (
        "XPHB 129",
        "Withdraw (Cost: 1d6). Immediately after the attack, you move up to half "
        "your Speed without provoking Opportunity Attacks.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "ctx.follow_up: no request walks the owner, so a Sneak Attack on another "
        "creature's turn buys no Withdraw (FOLLOW)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "The feet are added to the turn's movement, so the policy may spend them "
        "later in the turn than immediately after the attack (FOLLOW)",
        "Everything the owner walks in the rest of the turn provokes nothing, not "
        "these feet alone (FOLLOW)",
    )
    # What it buys is movement; a trial sees the die it costs, two on a
    # Critical Hit.
    EXPECTATION = {
        "dealt": lambda at: (
            -3.5 * (21 - at.target_ac + at.dexterity + at.proficiency + 1) / 20
        ),
    }

    @hook("on_hit", order=1, gate=CunningStrike.ID)
    def withdraw(self, ctx: HitContext) -> R:
        """Pays the die, and hands the owner the feet and a Disengage. At Speed
        0 it costs nothing and does nothing."""
        rogue = self.creature
        feet = rogue.speed_ft // 2
        if not (feet and rogue.on_own_turn):
            return R.SKIPPED
        if not forgo(ctx, rogue, "withdraw", dice=1):
            return R.SKIPPED
        rogue.economy.grant_movement(feet)
        rest = Duration.until_end_of_current_turn()
        ctx.apply_effect(rogue, Disengaged(rogue, duration=rest))
        return R.APPLIED
