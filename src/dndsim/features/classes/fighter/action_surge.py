"""Action Surge (XPHB 91)."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, ActionKind, RecoveryTrigger

__all__ = ["ActionSurge", "Surge", "Surged"]

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, ALL),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class Surged(Effect):
    """Says that its owner has surged this turn."""

    __slots__ = ()

    ID = "fighter.surged"


class Surge(Action[None]):
    """Hands the actor one more Action, which may not be the Magic action, once
    on its own turn."""

    __slots__ = ()

    ID: ClassVar[str] = "fighter.action_surge"
    COST: ClassVar[ActionCost | None] = None

    def _permits(self) -> bool:
        actor = self.actor
        if not (actor.on_own_turn and actor.resources.can_spend(self.ID)):
            return False
        return not any(isinstance(effect, Surged) for effect in actor.effects)

    def _perform(self, rng: Rng) -> None:
        actor = self.actor
        actor.resources.spend(self.ID)
        actor.economy.grant(ActionCost.ACTION, barred=(ActionKind.MAGIC,))
        actor.effects.apply(
            Surged(actor, duration=Duration.until_end_of_current_turn())
        )


class ActionSurge(Feature):
    """The uses, and `Surge`, which expends them."""

    __slots__ = ()

    ID = Surge.ID
    CLASS = "Fighter"
    LEVEL = 2
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 91",
        "You can push yourself beyond your normal limits for a moment. On your turn, "
        "you can take one additional action, except the Magic action. Once you use "
        "this feature, you can't do so again until you finish a Short or Long Rest. "
        "Starting at level 17, you can use it twice before a rest but only once on a "
        "turn.",
    )
    # If the action is the Attack action; no key is any other.
    BUFF_PROFILE = Perturbation(
        extra_attacks=lambda f: f.creature.economy.attacks_per_action,
        duration=Duration.until_end_of_current_turn(),
    )
    EXPECTATION = {
        # Beside Extra Attack, two attacks more with the trial's greatsword, in
        # one round of them all, or in two from level 17.
        "dealt": lambda at: (
            (1 + (at.level >= 17))
            * 2
            * (_hit(at) * (7 + at.strength) + 7 / 20)
            / at.rounds
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        uses = 1 + (owner.level >= 17)
        owner.resources.add(ResourceSpec(self.ID, "Action Surge", uses, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Surge`."""
        return (Surge(self.creature),)


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
