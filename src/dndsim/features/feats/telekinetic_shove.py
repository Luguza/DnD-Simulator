"""`TelekineticShove`, the Bonus Action of Telekinetic (XPHB 208)."""

from typing import TYPE_CHECKING, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.follow_ups import resolve_follow_up
from dndsim.engine.saves import force_save, save_dc
from dndsim.engine.world import World
from dndsim.hooks.contexts import Against, Pull, Push
from dndsim.rules.enums import Ability, ActionCost, SaveOutcome

if TYPE_CHECKING:
    from dndsim.features.feats.telekinetic import Telekinetic

__all__ = ["TelekineticShove"]


class TelekineticShove(Action[None]):
    """A Strength save against a move of 5 feet, for the nearest creature chosen that
    is in sight within 30 feet. Refused when no enemy is."""

    __slots__ = ("telekinetic", "world")

    ID: ClassVar[str] = "feat.telekinetic"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(
        self, actor: Creature, world: World, telekinetic: "Telekinetic"
    ) -> None:
        super().__init__(actor)
        self.world = world
        self.telekinetic = telekinetic

    def _in_sight(self) -> list[Creature]:
        me = self.actor
        near = me.within(30)
        return [one for one in self.world if one in near and me.can_see(one)]

    def _permits(self) -> bool:
        return any(one.is_enemy_of(self.actor) for one in self._in_sight())

    def _perform(self, rng: Rng) -> None:
        me, in_sight = self.actor, self._in_sight()
        chosen = [one for one in self.choices["creature"] if one in in_sight]
        targets = sorted(chosen, key=me.distance_to)[:1]
        move = Push if self.choices["way"] == "away" else Pull
        with one_event(me):
            saves = force_save(
                me,
                targets,
                ability=Ability.STRENGTH,
                dc=save_dc(me, self.telekinetic.raised),
                rng=rng,
                against=Against(self.ID),
                log=self.world.log,
            )
            for one, save in zip(targets, saves, strict=True):
                if save.outcome is SaveOutcome.FAILURE:
                    resolve_follow_up(self.world, self.ID, move(one, me, 5))
