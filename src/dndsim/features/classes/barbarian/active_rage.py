"""`active_rage()`, which every feature that asks for an active Rage asks."""

from dndsim.creatures.creature import Creature
from dndsim.features.classes.barbarian.raging import Raging

__all__ = ["active_rage"]


def active_rage(creature: Creature) -> Raging | None:
    """The Rage active on `creature`, or `None`. Each Rage entered is a new
    object, and one extended stays the same."""
    return next((e for e in creature.effects if type(e) is Raging), None)
