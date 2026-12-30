"""Psi-Powered Leap (XPHB 99). `soaring.py` is its Commands and what they leave."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.fighter.psi_warrior.soaring import Leap, RestoreLeap
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["PsiPoweredLeap"]

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, ALL),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class PsiPoweredLeap(Feature):
    """The one use, `Leap`, which spends it, and `RestoreLeap`."""

    __slots__ = ()

    ID = Leap.ID
    CLASS = "Fighter"
    SUBCLASS = "Psi Warrior"
    LEVEL = 7
    COMMANDS: ClassVar[tuple[str, ...]] = (Leap.ID, RestoreLeap.ID)
    SOURCE_REF = (
        "XPHB 99",
        "As a Bonus Action, you gain a Fly Speed equal to twice your Speed until the "
        "end of the current turn. Once you take this Bonus Action, you can't do so "
        "again until you finish a Short or Long Rest unless you expend a Psionic "
        "Energy Die (no action required) to restore your use of it.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "it flies along the ground, over nobody and in everybody's reach: the grid "
        "has no height (SPEED)",
    )
    # No profile: no key is a Speed raised.
    EXPECTATION = "Speed: nobody moves in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(ResourceSpec(self.ID, "Psi-Powered Leap", 1, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both."""
        return (Leap(self.creature), RestoreLeap(self.creature))
