"""Bonus Unarmed Strike, a benefit of Martial Arts (XPHB 101)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.monk.monk_weapons import fights_as_a_monk
from dndsim.features.classes.monk.strikes import Strikes, strike_params
from dndsim.features.perturbation import Perturbation

__all__ = ["BonusStrike", "BonusUnarmedStrike"]


class BonusStrike(Strikes):
    """One Unarmed Strike."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.bonus_unarmed_strike"

    def _permits(self) -> bool:
        return fights_as_a_monk(self.actor) and super()._permits()

    def _perform(self, rng: Rng) -> None:
        self.strike(rng)


class BonusUnarmedStrike(Feature):
    """Offers `BonusStrike`."""

    __slots__ = ()

    ID = BonusStrike.ID
    CLASS = "Monk"
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = strike_params()
    SOURCE_REF = (
        "XPHB 101",
        "You can make an Unarmed Strike as a Bonus Action. Martial Arts. You gain the "
        "following benefits while you are unarmed or wielding only Monk weapons and "
        "you aren't wearing armor or wielding a Shield.",
    )
    # For a Bonus Action, and an Unarmed Strike whatever is wielded, which no key says.
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # 1 and Strength, and no die for a Critical Hit to double.
        "dealt": lambda at: (
            (21 - at.target_ac + at.strength + at.proficiency) / 20 * (1 + at.strength)
        ),
    }

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`BonusStrike`."""
        return (BonusStrike(self.creature, world),)
