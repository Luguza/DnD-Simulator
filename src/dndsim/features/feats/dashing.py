"""What Speedy gives its owner: for good, and after a Dash (XPHB 208)."""

from typing import ClassVar

from dndsim.creatures.effects import Effect
from dndsim.rules.enums import MovementRule

__all__ = ["Dashing", "Hastened"]


class Hastened(Effect):
    """10 feet more Speed."""

    __slots__ = ()

    ID = "feat.speedy.hastened"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 208",
        "Your Speed increases by 10 feet.",
    )

    @property
    def speed_change_ft(self) -> int:
        return 10


class Dashing(Effect):
    """Difficult Terrain at no extra cost."""

    __slots__ = ()

    ID = "feat.speedy.dashing"
    MOVEMENT_RULES: ClassVar[frozenset[MovementRule]] = frozenset(
        {MovementRule.IGNORES_DIFFICULT_TERRAIN}
    )
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 208",
        "Difficult Terrain doesn't cost you extra movement for the rest of that turn.",
    )
