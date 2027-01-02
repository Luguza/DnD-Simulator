"""Elemental Burst (XPHB 106). `burst.py` is its Command."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.elements.attuned import ELEMENTS
from dndsim.features.classes.monk.elements.burst import Burst
from dndsim.features.classes.monk.martial_arts_column import martial_arts_dice
from dndsim.features.params import Param

__all__ = ["ElementalBurst"]


class ElementalBurst(Feature):
    """Offers `Burst`."""

    __slots__ = ("dice",)

    ID = Burst.ID
    CLASS = "Monk"
    SUBCLASS = "Elements"
    LEVEL = 6
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "at",
            "on whom to centre it, or else any enemy; everybody within 20 feet of "
            "them is caught, you too",
            selects=True,
            default="farthest of enemies",
        ),
        Param(
            "element",
            "the damage it deals",
            options=tuple(ELEMENTS),
            default="thunder",
        ),
    )
    SOURCE_REF = (
        "XPHB 106, 101",
        "As a Magic action, you can expend 2 Focus Points to cause elemental energy to "
        "burst in a 20-foot-radius Sphere centered on a point within 120 feet of "
        "yourself. Choose a damage type: Acid, Cold, Fire, Lightning, or Thunder. Each "
        "creature in the Sphere must make a Dexterity saving throw. On a failed save, "
        "a creature takes damage of the chosen type equal to three rolls of your "
        "Martial Arts die. On a successful save, a creature takes half as much damage. "
        "Monk's Focus. Some features that use Focus Points require your target to make "
        "a saving throw. The save DC equals 8 plus your Wisdom modifier and "
        "Proficiency Bonus.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the Sphere is centred on a creature, not on any point the player likes, such "
        "as one that leaves an ally out: no `Param` names a square (SQUARE)",
    )
    # No profile: no key is damage to everybody in an area.
    EXPECTATION = {
        # For the one attack of the action, of 1 and Strength.
        "dealt": lambda at: (
            _burst(at, at.foe_saves["dexterity"])
            - (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            * (1 + at.strength)
        ),
        # The owner is caught, and the ally, which saves as the foe does.
        "taken": lambda at: (
            _burst(at, at.dexterity) + _burst(at, at.foe_saves["dexterity"])
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        die = martial_arts_dice(tables, owner)
        self.dice = Dice(3 * die.count, die.sides)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Burst`."""
        return (Burst(self.creature, world, self.dice),)


def _burst(at: Any, bonus: int) -> float:
    """Three d6s, d8s from level 5 or d10s from 11, to one that saves with `bonus`;
    half of them, rounding down, is 1/4 less than half."""
    whole = 3 * (3.5 + (at.level >= 5) + (at.level >= 11))
    fail = (7 + at.wisdom + at.proficiency - bonus) / 20
    return float(fail * whole + (1 - fail) * (whole / 2 - 1 / 4))
