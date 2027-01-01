"""The Commands of Celestial Revelation (XPHB 186): `Transform`, and `Revert`, which
ends it."""

from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.conditions.frightened import Frightened
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.query import enemies_of
from dndsim.engine.saves import force_save, save_dc
from dndsim.engine.world import World
from dndsim.features.species.aasimar.transformed import SHROUD, Transformed
from dndsim.hooks.contexts import Against
from dndsim.rules.enums import Ability, ActionCost, SaveOutcome

__all__ = ["Revert", "Transform"]


class Transform(Action[None]):
    """The Bonus Action: expends the use for the option chosen."""

    __slots__ = ("world",)

    ID: ClassVar[str] = "species.aasimar.celestial_revelation"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, world: World) -> None:
        super().__init__(actor)
        self.world = world

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        me = self.actor
        me.resources.spend(self.ID)
        option = self.choices["option"]
        with one_event(me):
            me.effects.apply(Transformed(me, option))
            if option == SHROUD:
                self._frighten(rng)

    def _frighten(self, rng: Rng) -> None:
        """Forces the save on each enemy within 10 feet."""
        me, world = self.actor, self.world
        near = [one for one in enemies_of(world, me) if me.distance_to(one) <= 10]
        saves = force_save(
            me,
            near,
            ability=Ability.CHARISMA,
            dc=save_dc(me, Ability.CHARISMA),
            rng=rng,
            against=Against(self.ID, Frightened.CONDITIONS),
            log=world.log,
        )
        until = Duration.until_end_of_next_turn_of(me.initiative)
        for one, save in zip(near, saves, strict=True):
            if save.outcome is SaveOutcome.FAILURE:
                one.effects.apply(Frightened(one, duration=until, caster=me))


class Revert(Action[None]):
    """Ends the transformation, such as an Inner Radiance that burns an ally."""

    __slots__ = ()

    ID: ClassVar[str] = "species.aasimar.celestial_revelation_end"
    COST: ClassVar[ActionCost | None] = None

    def _held(self) -> list[Transformed]:
        return [one for one in self.actor.effects if isinstance(one, Transformed)]

    def _permits(self) -> bool:
        return bool(self._held())

    def _perform(self, rng: Rng) -> None:
        for one in self._held():
            self.actor.effects.remove(one)
