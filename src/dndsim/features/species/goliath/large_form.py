"""Large Form (XPHB 192)."""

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
from dndsim.hooks.contexts import AbilityCheckContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, ActionCost, RecoveryTrigger

__all__ = ["Enlarged", "Grow", "LargeForm"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class Enlarged(Effect):
    """10 feet more Speed, and Advantage on Strength checks."""

    __slots__ = ()

    ID = "species.goliath.enlarged"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 192",
        "For that duration, you have Advantage on Strength checks, and your Speed "
        "increases by 10 feet.",
    )

    @property
    def speed_change_ft(self) -> int:
        return 10

    @hook("on_ability_check")
    def strength(self, ctx: AbilityCheckContext) -> R:
        """Gives the Advantage."""
        if ctx.ability is not Ability.STRENGTH:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED


class Grow(Action[None]):
    """The Bonus Action: `Enlarged` for 10 minutes, for the one use."""

    __slots__ = ()

    ID: ClassVar[str] = "species.goliath.large_form"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        me = self.actor
        me.resources.spend(self.ID)
        me.effects.apply(Enlarged(me, duration=Duration.minutes(10)))


class LargeForm(Feature):
    """The use, and `Grow`, which expends it."""

    __slots__ = ()

    ID = Grow.ID
    LEVEL = 5
    COMMANDS: ClassVar[tuple[str, ...]] = (Grow.ID,)
    SOURCE_REF = (
        "XPHB 192",
        "Starting at character level 5, you can change your size to Large as a Bonus "
        "Action if you're in a big enough space. This transformation lasts for 10 "
        "minutes or until you end it (no action required). For that duration, you "
        "have Advantage on Strength checks, and your Speed increases by 10 feet. Once "
        "you use this trait, you can't use it again until you finish a Long Rest.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "a creature's size is its stat block's for the whole fight: becoming Large, "
        "and the big enough space that asks for (FORM)",
        "ending the transformation at will, which only the size gives a reason to "
        "(FORM)",
    )
    # No profile: `speed` is the feet a creature is left with, and no key is a check.
    EXPECTATION = "Speed and Strength checks: a trial has neither walk nor check"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(ResourceSpec(self.ID, "Large Form", 1, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Grow`."""
        return (Grow(self.creature),)
