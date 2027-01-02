"""Improved Combat Superiority (XPHB 94)."""

from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import IMPROVED

__all__ = ["ImprovedCombatSuperiority"]


class ImprovedCombatSuperiority(Feature):
    """A d10 for each Superiority Die: `superiority_die()` looks for this feature."""

    __slots__ = ()

    ID = IMPROVED
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 10
    SOURCE_REF = ("XPHB 94", "Your Superiority Die becomes a d10.")
    # No profile: a die is worth what the maneuver it goes on is.
    EXPECTATION = {
        # Beside a maneuver on each hit: a d10 for a d8, two on a Critical Hit.
        "dealt": lambda at: (
            (5.5 - 4.5) * (21 - at.target_ac + at.strength + at.proficiency + 1) / 20
        ),
    }
