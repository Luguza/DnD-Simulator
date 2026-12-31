"""Feinting Attack, a Battle Master maneuver (XPHB 95)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.aimed_die import AimedDie
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
    superiority_die,
)
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import ActionCost

__all__ = ["Feint", "FeintingAttack"]


class Feint(Action[None]):
    """The Bonus Action, against the first creature chosen that is within 5 feet.
    The die is kept when none is."""

    __slots__ = ()

    ID: ClassVar[str] = "maneuver.feinting_attack"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        me = self.actor
        return has_die(me) and any(me.is_enemy_of(one) for one in me.within(5))

    def _perform(self, rng: Rng) -> None:
        actor = self.actor
        near = actor.within(5)
        targets = [one for one in self.choices["creature"] if one in near]
        if targets:
            spend_die(actor)
            actor.effects.apply(AimedDie(actor, targets[0], feinted=True))


class FeintingAttack(Feature):
    """Offers `Feint`."""

    __slots__ = ()

    ID = Feint.ID
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "creature",
            "whom to feint against, within 5 feet",
            selects=True,
            default="nearest of enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 95, 93",
        "As a Bonus Action, you can expend one Superiority Die to feint, choosing one "
        "creature within 5 feet of yourself as your target. You have Advantage on your "
        "next attack roll against that target this turn. If that attack hits, add the "
        "Superiority Die to the attack's damage roll. Combat Superiority. You can use "
        "only one maneuver per attack.",
    )
    # Against one creature, and one attack, which no key says.
    BUFF_PROFILE = Perturbation(
        advantage=True,
        damage_per_hit=lambda f: Amount(superiority_die(f.creature)),
        duration=Duration.until_end_of_current_turn(),
    )
    EXPECTATION = {
        # Two d20s for one: a hit is missed only if both miss.
        "hit": lambda at: 1 - (1 - _hit(at)) ** 2,
        # The trial's greatsword on the hits gained, h - h * h, with 39/400 for 1/20
        # of its Critical Hits' second dice; and a d8 on every hit, two on a critical.
        "dealt": lambda at: (
            (7 + at.strength) * _hit(at) * (1 - _hit(at))
            + 7 * 19 / 400
            + 4.5 * (1 - (1 - _hit(at)) ** 2 + 39 / 400)
        ),
    }

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Feint`."""
        return (Feint(self.creature),)


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
