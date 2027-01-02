"""Psychic Teleportation (XPHB 136)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.rogue.soulknife.thrown_step import ThrownStep
from dndsim.features.params import Param

__all__ = ["PsychicTeleportation"]


class PsychicTeleportation(Feature):
    """Offers `ThrownStep`."""

    __slots__ = ("die",)

    ID = ThrownStep.ID
    CLASS = "Rogue"
    SUBCLASS = "Soulknife"
    LEVEL = 9
    COMMANDS: ClassVar[tuple[str, ...]] = (ThrownStep.ID,)
    PARAMS = (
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
        Param("feet", "how far, if the roll allows it", default="30"),
    )
    SOURCE_REF = (
        "XPHB 136",
        "As a Bonus Action, you manifest a Psychic Blade, expend one Psionic Energy "
        "Die and roll it, and throw the blade at an unoccupied space you can see up "
        "to a number of feet away equal to 10 times the number rolled. You then "
        "teleport to that space, and the blade vanishes.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the space is the farthest free one in sight straight away from a creature "
        "or straight toward it, within the feet asked for before the roll and the "
        "roll itself, instead of whichever the player likes once it is rolled: no "
        "`Param` names a square. A roll too low for the only free space there "
        "expends the die and moves nobody (SQUARE)",
    )
    # No profile: no key says where a creature stands.
    EXPECTATION = "Position: nobody walks in a trial, so where the owner stands is free"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.die = self.table_dice("Die Size")

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`ThrownStep`."""
        return (ThrownStep(self.creature, world, self.die),)
