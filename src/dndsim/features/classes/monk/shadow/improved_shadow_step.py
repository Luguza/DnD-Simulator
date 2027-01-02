"""Improved Shadow Step (XPHB 105). `from_the_shadows.py` is where it goes and what it
leaves."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.engine.follow_ups import resolve_follow_up
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.features.classes.monk.shadow.from_the_shadows import (
    FromTheShadows,
    space_by,
)
from dndsim.features.classes.monk.strikes import Strikes, strike_params
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Teleport

__all__ = ["ImprovedShadowStep", "ShadowStrike"]


class ShadowStrike(Strikes):
    """The Bonus Action, for a Focus Point: a teleport to the side of the first
    creature chosen that it can reach, or else of any enemy, and an Unarmed Strike."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.shadow.improved_shadow_step"

    def _permits(self) -> bool:
        me, world = self.actor, self.world
        return has_point(me) and any(
            space_by(world, me, enemy) is not None for enemy in enemies_of(world, me)
        )

    def _perform(self, rng: Rng) -> None:
        me, world = self.actor, self.world
        others = (*self.choices["beside"], *enemies_of(world, me))
        spaces = (space_by(world, me, one) for one in others)
        space = next(each for each in spaces if each is not None)
        spend_point(me)
        resolve_follow_up(world, self.ID, Teleport(me, space))
        me.effects.apply(FromTheShadows(me))
        self.strike(rng)


class ImprovedShadowStep(Feature):
    """Offers `ShadowStrike`."""

    __slots__ = ()

    ID = ShadowStrike.ID
    CLASS = "Monk"
    SUBCLASS = "Shadow"
    LEVEL = 11
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "beside",
            "whom to appear beside, or else any enemy; `nearest` is nearest to you",
            selects=True,
            default="nearest of enemies",
        ),
        *strike_params(),
    )
    SOURCE_REF = (
        "XPHB 105",
        "You can draw on your Shadowfell connection to empower your teleportation. "
        "When you use your Shadow Step, you can expend 1 Focus Point to remove the "
        "requirement that you must start and end in Dim Light or Darkness for that use "
        "of the feature. As part of this Bonus Action, you can make an Unarmed Strike "
        "immediately after you teleport. Shadow Step. While entirely within Dim Light "
        "or Darkness, you can use a Bonus Action to teleport up to 60 feet to an "
        "unoccupied space you can see that is also in Dim Light or Darkness. You then "
        "have Advantage on the next melee attack you make before the end of the "
        "current turn.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the space is the free one in sight beside a creature that is nearest to the "
        "owner, not whichever the player likes: no `Param` names a square (SQUARE)",
    )
    # For a Focus Point and a Bonus Action. The strike has Advantage and no other
    # attack does, which no key says, nor where a creature stands.
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # 1 and Strength, and no die for a Critical Hit to double.
        "dealt": lambda at: (1 - (1 - _hit(at)) ** 2) * (1 + at.strength),
    }

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`ShadowStrike`."""
        return (ShadowStrike(self.creature, world),)


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
