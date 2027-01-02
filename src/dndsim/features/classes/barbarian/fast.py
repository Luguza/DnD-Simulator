"""`Fast`, what Fast Movement gives the Barbarian (XPHB 53)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect

__all__ = ["Fast"]


class Fast(Effect):
    """10 feet more Speed, out of Heavy armour."""

    __slots__ = ("creature",)

    ID = "barbarian.fast"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 53",
        "Your speed increases by 10 feet while you aren't wearing Heavy armor.",
    )

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.creature = owner

    @property
    def speed_change_ft(self) -> int:
        # Heavy armour is the shape with no ability added (`Armour.heavy()`).
        return 10 if self.creature.armour.abilities else 0
