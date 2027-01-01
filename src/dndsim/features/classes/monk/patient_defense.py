"""Patient Defense (XPHB 101)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.actions.disengage import Disengage, disengaged
from dndsim.actions.dodge import Dodge, Dodging
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost

__all__ = ["FocusedDefense", "PatientDefense", "PatientDisengage"]


class PatientDisengage(Disengage):
    """The Disengage action, as a Bonus Action."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.patient_defense"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION


class FocusedDefense(Disengage):
    """The Disengage and the Dodge action, as a Bonus Action and a Focus Point; not
    while the actor has the benefits of both. What rides it follows them."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.patient_defense_focus"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        actor = self.actor
        dodging = any(isinstance(effect, Dodging) for effect in actor.effects)
        return has_point(actor) and not (dodging and disengaged(actor))

    def _perform(self, rng: Rng) -> None:
        spend_point(self.actor)
        super()._perform(rng)
        self.fold(Dodge(self.actor), rng=rng)
        self.take_riders(rng)


class PatientDefense(Feature):
    """Offers the one that is free and the one that is not."""

    __slots__ = ()

    ID = PatientDisengage.ID
    CLASS = "Monk"
    LEVEL = 2
    COMMANDS: ClassVar[tuple[str, ...]] = (PatientDisengage.ID, FocusedDefense.ID)
    SOURCE_REF = (
        "XPHB 101",
        "You can take the Disengage action as a Bonus Action. Alternatively, you can "
        "expend 1 Focus Point to take both the Disengage and the Dodge actions as a "
        "Bonus Action.",
    )
    # With the Focus Point. No key is the Disengage action, or Advantage on the
    # Dexterity saves the Dodge action also gives.
    BUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        "foe_hit": lambda at: _hit(at) ** 2,
        # Two attacks a round on the owner: h - h * h fewer hits, and 1/400 for 1/20
        # of the Critical Hits.
        "taken": lambda at: (
            -2
            * (
                (3.5 * at.foe_dice + at.foe_flat) * _hit(at) * (1 - _hit(at))
                + 3.5 * at.foe_dice * 19 / 400
            )
        ),
    }

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both."""
        return (PatientDisengage(self.creature), FocusedDefense(self.creature))


def _hit(at: Any) -> float:
    """How often one d20 of the foe's hits the owner."""
    return float(21 - at.own_ac + at.foe_to_hit) / 20
