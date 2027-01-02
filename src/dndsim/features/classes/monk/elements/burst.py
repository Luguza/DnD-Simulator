"""`Burst`, the Magic action of Elemental Burst (XPHB 106)."""

from collections.abc import Sequence
from typing import ClassVar

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.query import enemies_of
from dndsim.engine.saves import force_save, save_for_half
from dndsim.engine.world import World
from dndsim.features.areas import in_sphere
from dndsim.features.classes.monk.elements.attuned import ELEMENTS
from dndsim.features.classes.monk.focus import FOCUS, focus_dc
from dndsim.hooks.contexts import Against
from dndsim.rules.enums import Ability, ActionCost, ActionKind

__all__ = ["Burst"]


class Burst(Action[None]):
    """The Magic action: two Focus Points, and a Sphere on the first creature chosen
    that it can reach, or else on any enemy."""

    __slots__ = ("dice", "world")

    ID: ClassVar[str] = "monk.elements.elemental_burst"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.MAGIC

    def __init__(self, actor: Creature, world: World, dice: Dice) -> None:
        super().__init__(actor)
        self.world = world
        self.dice = dice

    def _among(self, creatures: Sequence[Creature]) -> list[Creature]:
        me, clear = self.actor, self.world.in_line_of_sight
        return [e for e in creatures if me.distance_to(e) <= 120 and clear(me, e)]

    def _permits(self) -> bool:
        me = self.actor
        enemies = enemies_of(self.world, me)
        return me.resources.can_spend(FOCUS, 2) and bool(self._among(enemies))

    def _perform(self, rng: Rng) -> None:
        me, world, log = self.actor, self.world, self.world.log
        me.resources.spend(FOCUS, 2)
        at = self._among((*self.choices["at"], *enemies_of(world, me)))[0]
        caught = in_sphere(world, me, at, 20)
        kind = ELEMENTS[self.choices["element"]]
        with one_event(me):
            saves = force_save(
                me,
                caught,
                ability=Ability.DEXTERITY,
                dc=focus_dc(me),
                rng=rng,
                against=Against(self.ID),
                halves_damage=True,
                log=log,
            )
            amounts = {kind: self.dice.roll(rng)}
            for one, save in zip(caught, saves, strict=True):
                if save.damage_share is not None:
                    share = save.damage_share
                    save_for_half(
                        one, amounts, rng=rng, share=share, attacker=me, log=log
                    )
