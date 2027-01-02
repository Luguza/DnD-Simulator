"""Draconic Flight (XPHB 187). `winged.py` is its Command and what it leaves."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.species.dragonborn.winged import SproutWings
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["DraconicFlight"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class DraconicFlight(Feature):
    """The one use, and `SproutWings`, which spends it."""

    __slots__ = ()

    ID = SproutWings.ID
    LEVEL = 5
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 187",
        "When you reach character level 5, you can channel draconic magic to give "
        "yourself temporary flight. As a Bonus Action, you sprout spectral wings on "
        "your back that last for 10 minutes or until you retract the wings (no action "
        "required) or have the Incapacitated condition. During that time, you have a "
        "Fly Speed equal to your Speed. Your wings appear to be made of the same "
        "energy as your Breath Weapon. Once you use this trait, you can't use it again "
        "until you finish a Long Rest.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "it flies along the ground, over nobody and in everybody's reach: the grid "
        "has no height (SPEED)",
        "no Command retracts the wings: with no height to come down from, they cost "
        "their owner nothing to keep (SPEED)",
    )
    # No profile: no key is a way to move.
    EXPECTATION = "Movement: nobody moves in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(ResourceSpec(self.ID, "Draconic Flight", 1, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`SproutWings`."""
        return (SproutWings(self.creature),)
