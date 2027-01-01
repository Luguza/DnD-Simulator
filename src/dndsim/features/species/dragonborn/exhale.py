"""`Exhale`, the attack of the Attack action that Breath Weapon replaces (XPHB 187)."""

from itertools import product
from typing import ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.query import enemies_of
from dndsim.engine.saves import force_save, save_dc, save_for_half
from dndsim.engine.world import World
from dndsim.features.areas import in_cone, in_line
from dndsim.hooks.contexts import Against
from dndsim.rules.enums import Ability, ActionCost, ActionKind, DamageType

__all__ = ["SHAPES", "Exhale"]

SHAPES: Final = {"cone": (in_cone, 15), "line": (in_line, 30)}
"""Who stands in each shape, and how many feet long it is."""


class Exhale(Action[None]):
    """One use, toward the first creature chosen that the shape chosen catches, or
    else any enemy it does; if it catches none, in the other shape."""

    __slots__ = ("damage_type", "dice", "world")

    ID: ClassVar[str] = "species.dragonborn.breath_weapon"
    COST: ClassVar[ActionCost | None] = ActionCost.ACTION
    KIND: ClassVar[ActionKind | None] = ActionKind.ATTACK
    ATTACKS: ClassVar[int] = 1
    ONCE_PER_ATTACK_ACTION: ClassVar[bool] = True

    def __init__(
        self, actor: Creature, world: World, dice: Dice, damage_type: DamageType
    ) -> None:
        super().__init__(actor)
        self.world = world
        self.dice = dice
        self.damage_type = damage_type

    def _caught(self, shape: str, at: Creature) -> tuple[Creature, ...]:
        """Who is in `shape` toward `at`; nobody if `at` is not."""
        if at is self.actor:
            return ()
        area, length_ft = SHAPES[shape]
        caught = area(self.world, self.actor, at, length_ft)
        return caught if at in caught else ()

    def _permits(self) -> bool:
        aims = product(SHAPES, enemies_of(self.world, self.actor))
        return self.actor.resources.can_spend(self.ID) and any(
            self._caught(shape, at) for shape, at in aims
        )

    def _perform(self, rng: Rng) -> None:
        me, log = self.actor, self.world.log
        me.resources.spend(self.ID)
        shapes = sorted(SHAPES, key=lambda shape: shape != self.choices["shape"])
        aims = product(shapes, (*self.choices["at"], *enemies_of(self.world, me)))
        caught = next(filter(None, (self._caught(*aim) for aim in aims)))
        with one_event(me):
            saves = force_save(
                me,
                caught,
                ability=Ability.DEXTERITY,
                dc=save_dc(me, Ability.CONSTITUTION),
                rng=rng,
                against=Against(self.ID),
                halves_damage=True,
                log=log,
            )
            amounts = {self.damage_type: self.dice.roll(rng)}
            for one, save in zip(caught, saves, strict=True):
                if (share := save.damage_share) is not None:
                    save_for_half(
                        one, amounts, rng=rng, share=share, attacker=me, log=log
                    )
