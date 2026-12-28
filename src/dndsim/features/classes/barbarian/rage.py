"""Rage (XPHB 51): its uses, and the Bonus Action that enters or extends it.
`docs/decisions.md` § w3d."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.rules.enums import ActionCost, DamageType, RecoveryTrigger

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


class EnterRage(Action[None]):
    """Enters a Rage for one use, or "Take a Bonus Action to extend your
    Rage" for none while one is active. What rides it is part of entering."""

    __slots__ = ("rage",)

    ID: ClassVar[str] = Rage.ID
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, rage: Rage) -> None:
        super().__init__(actor)
        self.rage = rage

    def _active(self) -> Raging | None:
        return next((e for e in self.actor.effects if type(e) is Raging), None)

    def _permits(self) -> bool:
        if self._active() is not None:
            return True
        actor = self.actor
        # Heavy armour is the shape with no ability added (`Armour.heavy()`).
        return bool(actor.armour.abilities) and actor.resources.can_spend(Rage.ID)

    def _perform(self, rng: Rng) -> None:
        active = self._active()
        if active is not None:
            active.refresh()
            return
        actor = self.actor
        actor.resources.spend(Rage.ID)
        duration = Duration.until_end_of_next_turn_of(actor.initiative)
        actor.effects.apply(Raging(actor, duration=duration, bonus=self.rage.bonus))
        self.take_riders(rng)
