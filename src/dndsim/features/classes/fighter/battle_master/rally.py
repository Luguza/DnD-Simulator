"""Rally, a Battle Master maneuver (XPHB 95)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.healing import grant_temp_hp
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
)
from dndsim.features.classes.fighter.battle_master.companions import companions
from dndsim.features.params import Param
from dndsim.rules.enums import ActionCost

__all__ = ["Bolster", "Rally"]


class Bolster(Action[None]):
    """The Bonus Action, for the first creature chosen that is a companion within
    30 feet. The die is kept when none is."""

    __slots__ = ("world",)

    ID: ClassVar[str] = "maneuver.rally"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, world: World) -> None:
        super().__init__(actor)
        self.world = world

    def _near(self) -> list[Creature]:
        actor = self.actor
        found = companions(actor, self.world)
        return [one for one in found if actor.distance_to(one) <= 30]

    def _permits(self) -> bool:
        return has_die(self.actor) and bool(self._near())

    def _perform(self, rng: Rng) -> None:
        actor, chosen = self.actor, self.choices["creature"]
        # In the policy's order.
        near = sorted((one for one in self._near() if one in chosen), key=chosen.index)
        if near:
            rolled = spend_die(actor).roll(rng)
            grant_temp_hp(near[0], rolled + actor.level // 2)


class Rally(Feature):
    """Offers `Bolster`."""

    __slots__ = ()

    ID = Bolster.ID
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "creature",
            "whom to bolster: the first ally within 30 feet",
            selects=True,
            default="allies",
        ),
    )
    SOURCE_REF = (
        "XPHB 95",
        "As a Bonus Action, you can expend one Superiority Die to bolster the resolve "
        "of a companion. Choose an ally of yours within 30 feet of yourself who can "
        "see or hear you. That creature gains Temporary Hit Points equal to the "
        "Superiority Die roll plus half your Fighter level (round down).",
    )
    # No profile: no key is temporary hit points.
    EXPECTATION = "Temporary hit points: no measure counts them"

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Bolster`."""
        return (Bolster(self.creature, world),)
