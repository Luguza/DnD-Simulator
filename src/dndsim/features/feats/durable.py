"""Durable, a General feat (XPHB 203). `speedy_recovery.py` is its Command."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.feats.speedy_recovery import SpeedyRecovery
from dndsim.hooks.contexts import DeathSaveContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Durable"]


class Durable(Feature):
    """Advantage on Death Saving Throws, and `SpeedyRecovery`."""

    __slots__ = ()

    ID = SpeedyRecovery.ID
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 203",
        "Defy Death. You have Advantage on Death Saving Throws. Speedy Recovery. As a "
        "Bonus Action, you can expend one of your Hit Point Dice, roll the die, and "
        "regain a number of Hit Points equal to the roll.",
    )
    # No profile: no key is healing or a Death Saving Throw.
    EXPECTATION = {
        # A die a round; a trial's is a d10.
        "healed": 5.5,
    }

    @hook("on_death_save")
    def defy_death(self, ctx: DeathSaveContext) -> R:
        """Grants the Advantage."""
        ctx.grant_advantage(self.ID)
        return R.APPLIED

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`SpeedyRecovery`."""
        return (SpeedyRecovery(self.creature),)
