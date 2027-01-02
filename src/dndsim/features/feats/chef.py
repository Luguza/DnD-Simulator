"""Chef, a General feat (XPHB 202). `treats.py` is its Command."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.treats import EatTreat
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["Chef"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class Chef(Feature):
    """The treats cooked as a Long Rest ends, and `EatTreat`."""

    __slots__ = ()

    ID = EatTreat.ID
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 202",
        "Replenishing Meal. As part of a Short Rest, you can cook special food if you "
        "have ingredients and Cook's Utensils on hand. You can prepare enough of this "
        "food for a number of creatures equal to 4 plus your Proficiency Bonus. At "
        "the end of the Short Rest, any creature who eats the food and spends one or "
        "more Hit Dice to regain Hit Points regains an extra 1d8 Hit Points. "
        "Bolstering Treats. With 1 hour of work or when you finish a Long Rest, you "
        "can cook a number of treats equal to your Proficiency Bonus if you have "
        "ingredients and Cook's Utensils on hand. These special treats last 8 hours "
        "after being made. A creature can use a Bonus Action to eat one of those "
        "treats to gain a number of Temporary Hit Points equal to your Proficiency "
        "Bonus.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_short_rest: who spends Hit Point Dice in a Short Rest, and how many: the "
        "extra 1d8 of Replenishing Meal (#125)",
        "a Command belongs to the creature whose feature offers it: another creature "
        "eating a treat (GRANT)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the ingredients and Cook's Utensils are taken as on hand (TOOL)",
        "no clock counts hours: treats come with a Long Rest alone, never with 1 hour "
        "of work, and do not go off after 8 (DAYS)",
    )
    # No profile: no key is Temporary Hit Points.
    EXPECTATION = "Temporary Hit Points: no measure counts them"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        treats = owner.proficiency_bonus
        owner.resources.add(
            ResourceSpec(self.ID, "Bolstering Treats", treats, _RECOVERY)
        )

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`EatTreat`."""
        return (EatTreat(self.creature),)
