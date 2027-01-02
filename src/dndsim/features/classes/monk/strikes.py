"""`Strikes`, a Bonus Action of Unarmed Strikes, each of any of the three options
(XPHB 101, 377)."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.actions.unarmed import Grapple, ShoveDown, ShovePush, UnarmedStrike
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.attack import PREVENTED, within_reach
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.params import Param
from dndsim.rules.enums import ActionCost

__all__ = ["Strikes", "strike_params"]

_DAMAGE: Final = "damage"
_OTHERS: Final[Mapping[str, type[Grapple | ShoveDown | ShovePush]]] = MappingProxyType(
    {each.ID: each for each in (Grapple, ShoveDown, ShovePush)}
)


def strike_params(which: str = "") -> tuple[Param, Param]:
    """What the policy chooses of one strike: `which` comes before the two names."""
    return (
        Param(
            f"{which}option",
            "what the Unarmed Strike does; damage where that cannot be done",
            options=(_DAMAGE, *_OTHERS),
            default=_DAMAGE,
        ),
        Param(
            f"{which}target",
            "whom it is against: the first of these it can be, or else any enemy",
            selects=True,
            default="enemies",
        ),
    )


class Strikes(Action[None]):
    """A Bonus Action whose `_perform()` calls `strike()` once for each."""

    __slots__ = ("world",)

    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def __init__(self, actor: Creature, world: World) -> None:
        super().__init__(actor)
        self.world = world

    def _permits(self) -> bool:
        me = self.actor
        near = (within_reach(me, e, UNARMED_STRIKE) for e in enemies_of(self.world, me))
        return any(near)

    def strike(self, rng: Rng, which: str = "") -> None:
        """Make the strike `strike_params(which)` chose, or the nearest thing to it
        that can still be made; none when no enemy is within reach."""
        option, chosen = self.choices[f"{which}option"], self.choices[f"{which}target"]
        others = enemies_of(self.world, self.actor)
        ways = [(option, each) for each in chosen]
        ways += [(_DAMAGE, each) for each in (*chosen, *others)]
        for way, target in ways:
            if self.fold(self._made(way, target), rng=rng) not in (None, PREVENTED):
                return

    def _made(self, way: str, target: Creature) -> Action[Any]:
        me, world = self.actor, self.world
        if way != _DAMAGE:
            return _OTHERS[way](me, target, world=world)
        made = UnarmedStrike(me, target, log=world.log, world=world)
        # What the policy reads as `trigger.*` is then this attack.
        for source in me.dispatcher.sources():
            if isinstance(source, OpportunityAttacks):
                made.trigger = source.trigger
        return made
