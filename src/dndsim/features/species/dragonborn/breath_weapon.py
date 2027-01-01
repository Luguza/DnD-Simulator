"""Breath Weapon (XPHB 187). `exhale.py` is its Command, and `ancestry.py` the table
it reads."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.params import Param
from dndsim.features.species.dragonborn.ancestry import ANCESTRY
from dndsim.features.species.dragonborn.exhale import SHAPES, Exhale
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["BreathWeapon"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class BreathWeapon(Feature):
    """The uses, and `Exhale`, which spends one."""

    __slots__ = ("dice",)

    ID = Exhale.ID
    LINEAGES = tuple(ANCESTRY)
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "shape",
            "a 15-foot Cone or a 30-foot Line; the other, if this catches no enemy",
            options=tuple(SHAPES),
            default="cone",
        ),
        Param(
            "at",
            "toward whom, or else any enemy; everybody in the area is caught, allies "
            "too",
            selects=True,
            default="first of enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 187",
        "When you take the Attack action on your turn, you can replace one of your "
        "attacks with an exhalation of magical energy in either a 15-foot Cone or a "
        "30-foot Line that is 5 feet wide (choose the shape each time). Each creature "
        "in that area must make a Dexterity saving throw (DC 8 plus your Constitution "
        "modifier and Proficiency Bonus). On a failed save, a creature takes 1d10 "
        "damage of the type determined by your Draconic Ancestry trait. On a "
        "successful save, a creature takes half as much damage. This damage increases "
        "by 1d10 when you reach character levels 5 (2d10), 11 (3d10), and 17 (4d10). "
        "You can use this Breath Weapon a number of times equal to your Proficiency "
        "Bonus, and you regain all expended uses when you finish a Long Rest. Draconic "
        "Ancestors. Black: Acid. Blue: Lightning. Brass: Fire. Bronze: Lightning. "
        "Copper: Acid. Gold: Fire. Green: Poison. Red: Fire. Silver: Cold. White: "
        "Cold.",
    )
    # No profile: no key is damage to everybody in an area.
    EXPECTATION = {
        # For the one attack of the action, of 1d8 and Strength.
        "dealt": lambda at: (
            _breath(at)
            - (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            * (4.5 + at.strength)
            - 4.5 / 20
        ),
        # The ally stands behind the foe, and saves as it does.
        "taken": lambda at: _breath(at),
    }

    def __init__(
        self, owner: Creature, *, tables: Tables = NO_TABLES, lineage: str
    ) -> None:
        super().__init__(owner, tables=tables, lineage=lineage)
        level = owner.level
        self.dice = Dice(1 + (level >= 5) + (level >= 11) + (level >= 17), 10)
        uses = owner.proficiency_bonus
        owner.resources.add(ResourceSpec(self.ID, "Breath Weapon", uses, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Exhale`."""
        return (Exhale(self.creature, world, self.dice, ANCESTRY[self.lineage]),)


def _breath(at: Any) -> float:
    """The d10s to one that saves with the foe's bonus; half of them, rounding down,
    is 1/4 less than half."""
    whole = 5.5 * (1 + (at.level >= 5) + (at.level >= 11) + (at.level >= 17))
    fail = (7 + at.constitution + at.proficiency - at.foe_saves["dexterity"]) / 20
    return float(fail * whole + (1 - fail) * (whole / 2 - 1 / 4))
