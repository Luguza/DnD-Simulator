"""Rage of the Wilds (XPHB 55): the animal chosen as a Rage is entered.
`wild_rage.py` is what each leaves, `eagle_rush.py` the Eagle's Bonus Action."""

from collections.abc import Mapping, Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.barbarian.wild_heart.eagle_rush import EagleRush, rush
from dndsim.features.classes.barbarian.wild_heart.wild_rage import (
    BEAR_RESISTS,
    Bear,
    Eagle,
    Wolf,
)
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.hooks.contexts import EffectContext, Referee
from dndsim.hooks.decorator import R, hook

__all__ = ["RageOfTheWilds"]

ANIMALS: Final[Mapping[str, type[Effect]]] = {
    "bear": Bear,
    "eagle": Eagle,
    "wolf": Wolf,
}


class RageOfTheWilds(Feature):
    """Adds the animal named by the entry for Rage to each Rage entered, and
    offers `EagleRush`."""

    __slots__ = ("option",)

    ID = EagleRush.ID
    CLASS = "Barbarian"
    SUBCLASS = "Wild Heart"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (EagleRush.ID,)
    RIDES: ClassVar[tuple[str, ...]] = ("barbarian.rage",)
    PARAMS = (
        Param(
            "animal",
            "the option a Rage is entered with; the Bonus Action is the eagle's",
            options=tuple(ANIMALS),
        ),
    )
    SOURCE_REF = (
        "XPHB 55",
        "Your Rage taps into the primal power of animals. Whenever you activate "
        "your Rage, you gain one of the following options of your choice. Bear. "
        "While your Rage is active, you have Resistance to every damage type "
        "except Force, Necrotic, Psychic, and Radiant. Eagle. When you activate "
        "your Rage, you can take the Disengage and Dash actions as part of that "
        "Bonus Action. While your Rage is active, you can take a Bonus Action to "
        "take both of those actions. Wolf. While your Rage is active, your allies "
        "have Advantage on attack rolls against any enemy of yours within 5 feet "
        "of you.",
    )
    # The Bear's. The Wolf's is `advantage=True` on `allies`, against the enemies
    # within 5 feet of the owner, and a feature has one profile for all its
    # options; no key says what the Eagle does.
    BUFF_PROFILE = Perturbation(
        damage_taken=Resistance(frozenset(BEAR_RESISTS)), duration=Duration.minutes(10)
    )
    EXPECTATION = {
        # The Bear's: the attack of a type Rage leaves whole is halved. Half of
        # d6s, rounding down, keeps off 1/4 more.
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
        self.option: Effect | None = None

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        """Gives the option chosen, and the Eagle's two actions at once."""
        animal = ANIMALS[command.choices["animal"]]
        self.option = self.creature.effects.apply(animal(self.owner))
        if animal is Eagle:
            rush(command, rng)

    @hook("on_effect_expired")
    def rage_over(self, ctx: EffectContext) -> R:
        """Takes the option away with the Rage."""
        if self.option is None or not isinstance(ctx.effect, Raging):
            return R.SKIPPED
        self.creature.effects.remove(self.option)
        self.option = None
        return R.APPLIED

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`EagleRush`."""
        return (EagleRush(self.creature),)
