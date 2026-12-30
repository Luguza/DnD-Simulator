"""Second Wind (XPHB 91)."""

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
from dndsim.rules.enums import ActionCost, RecoveryTrigger

__all__ = ["CatchBreath", "SecondWind"]

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, 1),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class CatchBreath(Action[None]):
    """The Bonus Action: expends a use and heals 1d10 plus the actor's level.
    What rides it follows the healing."""

    __slots__ = ()

    ID: ClassVar[str] = "fighter.second_wind"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        actor = self.actor
        actor.resources.spend(self.ID)
        heal(actor, rng=rng, dice=Dice(1, 10), flat=actor.level, healer=actor)
        self.take_riders(rng)


class SecondWind(Feature):
    """The uses, and `CatchBreath`, which expends them."""

    __slots__ = ()

    ID = CatchBreath.ID
    CLASS = "Fighter"
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 91",
        "You have a limited well of physical and mental stamina that you can draw "
        "on. As a Bonus Action, you can use it to regain Hit Points equal to 1d10 "
        "plus your Fighter level. You can use this feature twice. You regain one "
        "expended use when you finish a Short Rest, and you regain all expended uses "
        "when you finish a Long Rest. When you reach certain Fighter levels, you gain "
        "more uses of this feature, as shown in the Second Wind column of the Fighter "
        "Features table.",
    )
    # No profile: no key is healing.
    EXPECTATION = {
        # Two uses, three from level 4 and four from 10, one a round.
        "healed": lambda at: (
            (2 + (at.level >= 4) + (at.level >= 10)) * (5.5 + at.level) / at.rounds
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        uses = self.table_int("Second Wind")
        owner.resources.add(ResourceSpec(self.ID, "Second Wind", uses, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`CatchBreath`."""
        return (CatchBreath(self.creature),)
