"""Rage (XPHB 51): its uses. `enter_rage.py` is the Bonus Action that spends them.
`docs/decisions.md` § w3d."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.enter_rage import EnterRage
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.rules.enums import DamageType, RecoveryTrigger

__all__ = ["EnterRage", "Rage"]

_RECOVERY: Final = (
    Recovery(RecoveryTrigger.SHORT_REST, 1),
    Recovery(RecoveryTrigger.LONG_REST, ALL),
)


class Rage(Feature):
    """The Rages pool, and `enter()`, the Command that spends it."""

    __slots__ = ("bonus",)

    ID = "barbarian.rage"
    CLASS = "Barbarian"
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    SOURCE_REF = (
        "XPHB 51",
        "You can enter it as a Bonus Action if you aren't wearing Heavy armor. "
        "You can enter your Rage the number of times shown for your Barbarian "
        "level in the Rages column of the Barbarian Features table. You regain "
        "one expended use when you finish a Short Rest, and you regain all "
        "expended uses when you finish a Long Rest.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "Heavy armor is read off the armour's shape, which natural armour "
        "shares, so a creature in natural armour cannot enter it either",
    )
    BUFF_PROFILE = Perturbation(
        damage_per_hit=lambda rage: rage.bonus,
        damage_taken=Resistance(
            frozenset(
                {DamageType.BLUDGEONING, DamageType.PIERCING, DamageType.SLASHING}
            )
        ),
        duration=Duration.minutes(10),
    )
    EXPECTATION = {
        # Rage Damage is +2, +3 from level 9 and +4 from 16, on each hit.
        "dealt": lambda at: (
            (2 + (at.level >= 9) + (at.level >= 16))
            * (21 - at.target_ac + at.strength + at.proficiency)
            / 20
        ),
        # The Slashing attack's half: of d6s, rounding down keeps off 1/4 more.
        "taken": lambda at: (
            -(
                (21 - at.own_ac + at.foe_to_hit)
                / 20
                * ((3.5 * at.foe_dice + at.foe_flat) / 2 + 1 / 4)
                + 3.5 * at.foe_dice / 2 / 20
            )
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.bonus = self.table_int("Rage Damage")
        maximum = self.table_int("Rages")
        owner.resources.add(ResourceSpec(self.ID, "Rage", maximum, _RECOVERY))

    def enter(self) -> "EnterRage":
        """The Bonus Action, offered to the owner."""
        return EnterRage(self.creature, self)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`enter()`."""
        return (self.enter(),)
