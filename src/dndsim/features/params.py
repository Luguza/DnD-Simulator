"""What a feature is built from: its class level, and the class tables its
scaling numbers are read from through `table_value()`.

`docs/decisions.md` § w3d.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from dndsim.content.tables import ClassTable, table_value
from dndsim.core.dice import Dice

__all__ = ["FeatureParams", "Scaling", "Tables"]

Tables = Mapping[tuple[str, str | None], ClassTable]
"""`class_tables()`'s return: every class and subclass table by key."""


@dataclass(frozen=True, slots=True)
class Scaling:
    """A column of a class's or subclass's table that a feature's number is
    read from, as in `Scaling("Barbarian", "Rage Damage")`."""

    class_name: str
    column: str
    subclass: str | None = None


@dataclass(frozen=True, slots=True)
class FeatureParams:
    """The class level a feature is held at, and the tables it reads."""

    level: int
    tables: Tables

    def number(self, scaling: Scaling) -> int:
        """`scaling`'s value at this level. Raises `TypeError` for a column of
        dice, and `table_value()`'s errors for a column or level it lacks."""
        value = self._value(scaling)
        if not isinstance(value, int):
            raise TypeError(f"{scaling.column} is a column of dice, not numbers")
        return value

    def dice(self, scaling: Scaling) -> Dice:
        """`scaling`'s value at this level. Raises `TypeError` for a column of
        numbers, and `table_value()`'s errors for a column or level it lacks."""
        value = self._value(scaling)
        if not isinstance(value, Dice):
            raise TypeError(f"{scaling.column} is a column of numbers, not dice")
        return value

    def _value(self, scaling: Scaling) -> int | Dice:
        return table_value(
            self.tables,
            scaling.class_name,
            scaling.column,
            self.level,
            scaling.subclass,
        )
