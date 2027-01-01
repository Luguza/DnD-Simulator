"""The Martial Arts column of the Monk Features table (XPHB 101), for a feature of a
subclass, whose own table is another."""

from dndsim.content.tables import table_value
from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.features.base import Tables

__all__ = ["martial_arts_dice"]


def martial_arts_dice(tables: Tables, monk: Creature) -> Dice:
    """The Martial Arts die at `monk`'s level. Raises `TypeError` for a column that
    holds no dice."""
    dice = table_value(tables, "Monk", "Martial Arts", monk.stats.level)
    if not isinstance(dice, Dice):
        raise TypeError(f"the Martial Arts column holds {dice}, not dice")
    return dice
