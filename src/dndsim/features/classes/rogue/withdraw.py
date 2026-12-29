"""The Withdraw effect of Cunning Strike (XPHB 129)."""

from dndsim.features.base import Feature
from dndsim.features.classes.rogue.cunning_strike import CunningStrike, forgo
from dndsim.features.params import Param
from dndsim.hooks.contexts import HitContext, MoveUpTo
from dndsim.hooks.decorator import R, hook

__all__ = ["Withdraw"]


class Withdraw(Feature):
    """One Sneak Attack die for a walk of half the owner's Speed that provokes
    nobody."""

    __slots__ = ()

    ID = "rogue.withdraw"
    CLASS = "Rogue"
    LEVEL = 5
    PARAMS = (
        Param(
            "withdraw",
            "where to, for 1d6; `hold` adds none",
            moves=True,
            default="hold",
        ),
    )
    SOURCE_REF = (
        "XPHB 129",
        "Withdraw (Cost: 1d6). Immediately after the attack, you move up to half "
        "your Speed without provoking Opportunity Attacks.",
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
        """Pays the die, and walks the owner once the attack is over. At Speed 0
        it costs nothing and does nothing."""
        rogue = self.creature
        feet = rogue.speed_ft // 2
        if not feet or not forgo(ctx, rogue, "withdraw", dice=1):
            return R.SKIPPED
        ctx.follow_up(MoveUpTo(rogue, feet, ctx.choices["withdraw"]))
        return R.APPLIED
