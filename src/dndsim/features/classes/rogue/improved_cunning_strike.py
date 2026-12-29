"""Improved Cunning Strike (XPHB 130): two effects on one Sneak Attack."""

from typing import ClassVar

from dndsim.features.classes.rogue.cunning_strike import CunningStrike

__all__ = ["ImprovedCunningStrike"]


class ImprovedCunningStrike(CunningStrike):
    """Cunning Strike with two effects: `with: {poison: 1, trip: 1}`, each of
    which takes its own dice through `forgo()`."""

    __slots__ = ()

    ID = "rogue.improved_cunning_strike"
    LEVEL = 11
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 130",
        "You can use up to two Cunning Strike effects when you deal Sneak Attack "
        "damage, paying the die cost for each effect.",
    )
    EFFECTS: ClassVar[int] = 2
