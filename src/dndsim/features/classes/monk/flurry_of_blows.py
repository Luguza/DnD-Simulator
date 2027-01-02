"""Flurry of Blows (XPHB 101)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.features.classes.monk.strikes import Strikes, strike_params
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackDeclaredContext

__all__ = ["Flurry", "FlurryOfBlows", "of_a_flurry"]


class Flurry(Strikes):
    """Two Unarmed Strikes for one Focus Point, one after the other. What rides it
    follows them."""

    __slots__ = ("feature",)

    ID: ClassVar[str] = "monk.flurry_of_blows"

    def __init__(self, feature: "FlurryOfBlows", world: World) -> None:
        super().__init__(feature.creature, world)
        self.feature = feature

    def _permits(self) -> bool:
        return has_point(self.actor) and super()._permits()

    def _perform(self, rng: Rng) -> None:
        spend_point(self.actor)
        self.strike(rng)
        self.strike(rng, "second_")
        self.take_riders(rng)

    def strike(self, rng: Rng, which: str = "") -> None:
        """`Strikes.strike()`, the feature `striking` meanwhile."""
        self.feature.striking = True
        super().strike(rng, which)
        self.feature.striking = False


class FlurryOfBlows(Feature):
    """Offers `Flurry`. `striking` is whether one of its strikes is being made."""

    __slots__ = ("striking",)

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
        "each after the one before has landed: one Command is one choice of the "
        "policy's (STEPS)",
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

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.striking = False

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Flurry`."""
        return (Flurry(self, world),)


def of_a_flurry(creature: Creature, attack: AttackDeclaredContext) -> bool:
    """Whether `attack`, which `creature` is making, is a strike of its Flurry of
    Blows."""
    held = (f for f in creature.dispatcher.sources() if isinstance(f, FlurryOfBlows))
    return not attack.opportunity and any(flurry.striking for flurry in held)
