"""Healing Hands (XPHB 186). `mending_touch.py` is its Command."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.params import Param
from dndsim.features.species.aasimar.mending_touch import MendingTouch
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["HealingHands"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class HealingHands(Feature):
    """The one use, and `MendingTouch`, which spends it."""

    __slots__ = ()

    ID = MendingTouch.ID
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "patient",
            "whom to heal: the first of these within 5 feet that lacks hit points",
            selects=True,
            default="allies",
        ),
        Param(
            "down",
            "whether an ally at 0 hit points comes before all others, `allies` being "
            "those that stand",
            default="True",
        ),
        Param(
            "own",
            "whether you come before them, after them or not at all",
            options=("first", "last", "never"),
            default="last",
        ),
    )
    SOURCE_REF = (
        "XPHB 186",
        "As a Magic action, you touch a creature and roll a number of d4s equal to "
        "your Proficiency Bonus. The creature regains a number of Hit Points equal to "
        "the total rolled. Once you use this trait, you can't use it again until you "
        "finish a Long Rest.",
    )
    # No profile: no key is healing.
    EXPECTATION = {
        "healed": lambda at: 2.5 * at.proficiency / at.rounds,
        # For the one attack of the action, of 1d8 and Strength.
        "dealt": lambda at: (
            -(
                (21 - at.target_ac + at.strength + at.proficiency)
                / 20
                * (4.5 + at.strength)
                + 4.5 / 20
            )
            / at.rounds
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(ResourceSpec(self.ID, "Healing Hands", 1, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`MendingTouch`."""
        return (MendingTouch(self.creature, world),)
