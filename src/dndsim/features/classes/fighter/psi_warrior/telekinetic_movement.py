"""Telekinetic Movement (XPHB 98)."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.fighter.psi_warrior.transport import (
    RestoreTransport,
    Transport,
)
from dndsim.features.params import Param
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["TelekineticMovement"]

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, ALL),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class TelekineticMovement(Feature):
    """The one use, `Transport`, which spends it, and `RestoreTransport`."""

    __slots__ = ()

    ID = Transport.ID
    CLASS = "Fighter"
    SUBCLASS = "Psi Warrior"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (Transport.ID, RestoreTransport.ID)
    PARAMS = (
        Param(
            "creatures",
            "whom to move: the first ally within 30 feet",
            selects=True,
            default="allies",
        ),
        Param(
            "way",
            "straight away from `of`, or straight toward it",
            options=("away", "toward"),
            default="away",
        ),
        Param(
            "of",
            "the creature `way` is measured from, `nearest` being nearest to you",
            selects=True,
            default="nearest of enemies",
        ),
        Param("feet", "how far, up to 30 feet", default="30"),
    )
    SOURCE_REF = (
        "XPHB 98",
        "You can move an object or a creature with your mind. As a Magic action, "
        "choose one target you can see within 30 feet of yourself; the target must be "
        "a loose object that is Large or smaller or one willing creature other than "
        "you. You transport the target up to 30 feet to an unoccupied space you can "
        "see. Alternatively, if the target is a Tiny object, you can transport it to "
        "or from your hand. Once you take this action, you can't do so again until "
        "you finish a Short or Long Rest unless you expend a Psionic Energy Die (no "
        "action required) to restore your use of it.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no object is on the field but a weapon its owner dropped, which only the "
        "owner can take up: moving a loose object, or a Tiny one to or from the hand "
        "(OBJECT)",
    )
    # "You can see" of the space: the field is open, so whoever sees the target sees
    # the spaces it is moved through.
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the target is moved straight away from a creature or straight toward it, and "
        "stops short of a creature in the way, instead of going to whichever space "
        "the player likes: no `Param` names a square (SQUARE)",
    )
    # No profile: no key says where a creature stands.
    EXPECTATION = "Position: nobody walks in a trial, so where the ally stands is free"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(ResourceSpec(self.ID, "Telekinetic Movement", 1, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both."""
        return (Transport(self.creature, world), RestoreTransport(self.creature))
