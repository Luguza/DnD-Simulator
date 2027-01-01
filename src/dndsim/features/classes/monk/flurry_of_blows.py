"""Flurry of Blows (XPHB 101)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.features.classes.monk.strikes import Strikes, strike_params
from dndsim.features.perturbation import Perturbation

__all__ = ["Flurry", "FlurryOfBlows"]


class Flurry(Strikes):
    """Two Unarmed Strikes for one Focus Point, one after the other. What rides it
    follows them."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.flurry_of_blows"

    def _permits(self) -> bool:
        return has_point(self.actor) and super()._permits()

    def _perform(self, rng: Rng) -> None:
        spend_point(self.actor)
        self.strike(rng)
        self.strike(rng, "second_")
        self.take_riders(rng)


class FlurryOfBlows(Feature):
    """Offers `Flurry`."""

    __slots__ = ()

    ID = Flurry.ID
    CLASS = "Monk"
    LEVEL = 2
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (*strike_params(), *strike_params("second_"))
    SOURCE_REF = (
        "XPHB 101",
        "You can expend 1 Focus Point to make two Unarmed Strikes as a Bonus Action.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the options and the targets of all the strikes are chosen at once, and not "
        "each after the one before has landed, and nobody walks between two of them: "
        "one Command is one choice of the policy's (#new STEPS)",
    )
    # For a Focus Point and a Bonus Action, and Unarmed Strikes whatever is wielded,
    # which no key says.
    BUFF_PROFILE = Perturbation(extra_attacks=2)
    EXPECTATION = {
        # Twice 1 and Strength, and no die for a Critical Hit to double.
        "dealt": lambda at: (
            2
            * (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            * (1 + at.strength)
        ),
    }

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Flurry`."""
        return (Flurry(self.creature, world),)
