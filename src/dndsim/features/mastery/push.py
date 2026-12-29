"""Push, a weapon mastery property (XPHB 214)."""

from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.features.params import Param
from dndsim.hooks.contexts import HitContext, Push
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import CELL_SIZE_FT, SIZE_ORDER
from dndsim.rules.enums import Mastery, Size

__all__ = ["PushMastery"]


class PushMastery(Feature):
    """A push of up to 10 feet on a hit."""

    __slots__ = ()

    ID = "mastery.push"
    PARAMS = (Param("feet", "how far to push, up to 10 feet", default="10"),)
    SOURCE_REF = (
        "XPHB 214",
        "If you hit a creature with this weapon, you can push the creature up to "
        "10 feet straight away from yourself if it is Large or smaller.",
    )
    # No profile: no key says where a creature stands.
    EXPECTATION = "Position: nobody walks in a trial, so where the foe stands is free"

    @hook("on_hit", gate=ID)
    def push(self, ctx: HitContext) -> R:
        """Pushes once the attack is over."""
        target, feet = ctx.defender, min(int(ctx.choices["feet"]), 10)
        if feet < CELL_SIZE_FT or SIZE_ORDER[target.size] > SIZE_ORDER[Size.LARGE]:
            return R.SKIPPED
        if not uses(self.creature, ctx.attack, Mastery.PUSH):
            return R.SKIPPED
        ctx.follow_up(Push(target, self.owner, feet))
        return R.APPLIED
