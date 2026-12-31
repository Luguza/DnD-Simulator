"""Evasive Footwork, a Battle Master maneuver (XPHB 95)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.actions.disengage import Disengage
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
    superiority_die,
)
from dndsim.features.classes.fighter.battle_master.raised_ac import RaisedAC
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import ActionCost

__all__ = ["EvasiveDisengage", "EvasiveFootwork"]


class EvasiveDisengage(Disengage):
    """The Disengage action as a Bonus Action and a die, which leaves a `RaisedAC`."""

    __slots__ = ()

    ID: ClassVar[str] = "maneuver.evasive_footwork"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return has_die(self.actor)

    def _perform(self, rng: Rng) -> None:
        actor = self.actor
        rolled = spend_die(actor).roll(rng)
        super()._perform(rng)
        actor.effects.apply(RaisedAC(actor, caster=actor, rolled=rolled))


class EvasiveFootwork(Feature):
    """Offers `EvasiveDisengage`."""

    __slots__ = ()

    ID = EvasiveDisengage.ID
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 95",
        "As a Bonus Action, you can expend one Superiority Die and take the Disengage "
        "action. You also roll the die and add the number rolled to your AC until the "
        "start of your next turn.",
    )
    # No key is the Disengage action.
    BUFF_PROFILE = Perturbation(
        target_ac=lambda f: Amount(superiority_die(f.creature)),
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        "foe_hit": lambda at: (21 - at.own_ac + at.foe_to_hit - 4.5) / 20,
        # 1d8 of the d20's faces fewer hit in each of the foe's two attacks on the
        # owner. The 20 still does, so no Critical Hit is lost.
        "taken": lambda at: -2 * 4.5 / 20 * (3.5 * at.foe_dice + at.foe_flat),
    }

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`EvasiveDisengage`."""
        return (EvasiveDisengage(self.creature),)
