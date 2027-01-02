"""Cloud's Jaunt, the boon of a Cloud Giant's descendant (XPHB 192). `jaunt.py` is the
Bonus Action."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.params import Param
from dndsim.features.species.goliath.jaunt import Jaunt

__all__ = ["CloudsJaunt"]


class CloudsJaunt(Feature):
    """Offers `Jaunt`."""

    __slots__ = ()

    ID = Jaunt.ID
    LINEAGES = ("Cloud Giant",)
    COMMANDS: ClassVar[tuple[str, ...]] = (Jaunt.ID,)
    PARAMS = (
        Param(
            "way",
            "as near to `of` as you can get, or as far from it",
            options=("toward", "away"),
            default="toward",
        ),
        Param(
            "of",
            "the creature `way` is measured from, `nearest` being nearest to you",
            selects=True,
            default="nearest of enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 192",
        "Choose one of the following benefits—a supernatural boon from your ancestry; "
        "you can use the chosen benefit a number of times equal to your Proficiency "
        "Bonus, and you regain all expended uses when you finish a Long Rest: Cloud's "
        "Jaunt (Cloud Giant). As a Bonus Action, you magically teleport up to 30 feet "
        "to an unoccupied space you can see.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the space is the free one in sight that is nearest to a creature or farthest "
        "from it, not whichever the player likes: no `Param` names a square (SQUARE)",
    )
    # No profile: no key says where a creature stands.
    EXPECTATION = "Position: nobody walks in a trial, so where the owner stands is free"

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Jaunt`."""
        return (Jaunt(self.creature, world),)
