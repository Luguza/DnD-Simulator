"""Wholeness of Body (XPHB 107)."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.healing import heal
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.martial_arts_column import martial_arts_dice
from dndsim.rules.enums import Ability, ActionCost, RecoveryTrigger

__all__ = ["Mend", "WholenessOfBody"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class Mend(Action[None]):
    """The Bonus Action: a use for `dice` and the Wisdom modifier, unless nothing is
    missing."""

    __slots__ = ("dice",)

    ID: ClassVar[str] = "monk.open_hand.wholeness_of_body"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, dice: Dice) -> None:
        super().__init__(actor)
        self.dice = dice

    def _permits(self) -> bool:
        me = self.actor
        return me.hp < me.max_hp and me.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        me = self.actor
        me.resources.spend(self.ID)
        rolled = self.dice.roll(rng) + me.modifier(Ability.WISDOM)
        heal(me, rng=rng, flat=max(rolled, 1), healer=me)


class WholenessOfBody(Feature):
    """The uses, and `Mend`, which expends them."""

    __slots__ = ("dice",)

    ID = Mend.ID
    CLASS = "Monk"
    SUBCLASS = "Open Hand"
    LEVEL = 6
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 107",
        "You gain the ability to heal yourself. As a Bonus Action, you can roll your "
        "Martial Arts die. You regain a number of Hit Points equal to the number "
        "rolled plus your Wisdom modifier (minimum of 1 Hit Point regained). You can "
        "use this feature a number of times equal to your Wisdom modifier (minimum of "
        "once), and you regain all expended uses when you finish a Long Rest.",
    )
    # No profile: no key is healing.
    EXPECTATION = {
        # 1d8, 1d10 from level 11, and a Wisdom modifier that is no penalty; a use a
        # round.
        "healed": lambda at: (
            max(at.wisdom, 1) * (4.5 + (at.level >= 11) + at.wisdom) / at.rounds
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = martial_arts_dice(tables, owner)
        uses = max(owner.modifier(Ability.WISDOM), 1)
        owner.resources.add(ResourceSpec(self.ID, "Wholeness of Body", uses, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Mend`."""
        return (Mend(self.creature, self.dice),)
