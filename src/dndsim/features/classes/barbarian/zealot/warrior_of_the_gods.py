"""Warrior of the Gods (XPHB 57): a pool of d12s to heal with."""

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
from dndsim.features.params import Param
from dndsim.rules.enums import ActionCost, RecoveryTrigger

__all__ = ["DivineHealing", "WarriorOfTheGods"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class DivineHealing(Action[None]):
    """The Bonus Action: expends `dice` of the pool, one at least and no more
    than are left, and heals what they roll."""

    __slots__ = ()

    ID: ClassVar[str] = "barbarian.zealot.warrior_of_the_gods"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        actor, wanted = self.actor, max(int(self.choices["dice"]), 1)
        count = min(wanted, actor.resources[self.ID].current)
        actor.resources.spend(self.ID, count)
        heal(actor, rng=rng, dice=Dice(count, 12), healer=actor)


class WarriorOfTheGods(Feature):
    """The pool, and `DivineHealing`, which spends it."""

    __slots__ = ()

    ID = DivineHealing.ID
    CLASS = "Barbarian"
    SUBCLASS = "Zealot"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (Param("dice", "how many d12s to expend, of those left", default="1"),)
    SOURCE_REF = (
        "XPHB 57",
        "A divine entity helps ensure you can continue the fight. You have a pool "
        "of four d12s that you can spend to heal yourself. As a Bonus Action, you "
        "can expend dice from the pool, roll them, and regain a number of Hit "
        "Points equal to the roll's total. Your pool regains all expended dice when "
        "you finish a Long Rest. The pool's maximum number of dice increases by one "
        "when you reach Barbarian levels 6 (5 dice), 12 (6 dice), and 17 (7 dice).",
    )
    # No profile: no key is healing.
    EXPECTATION = {
        # The whole pool, a die a round, over all the rounds.
        "healed": lambda at: (
            (4 + (at.level >= 6) + (at.level >= 12) + (at.level >= 17))
            * 6.5
            / at.rounds
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        dice = 4 + sum(owner.stats.level >= level for level in (6, 12, 17))
        owner.resources.add(
            ResourceSpec(self.ID, "Warrior of the Gods", dice, _RECOVERY)
        )

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`DivineHealing`."""
        return (DivineHealing(self.creature),)
