"""Commander's Strike, a Battle Master maneuver (XPHB 94). `directed_strike.py` is
its Command."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.directed_strike import Direct
from dndsim.features.params import Param

__all__ = ["CommandersStrike"]


class CommandersStrike(Feature):
    """Offers `Direct`."""

    __slots__ = ()

    ID = Direct.ID
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "companion",
            "who strikes: the first that can",
            selects=True,
            default="allies",
        ),
        Param(
            "target",
            "whom it attacks: the first it can",
            selects=True,
            default="enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 94",
        "When you take the Attack action on your turn, you can replace one of your "
        "attacks to direct one of your companions to strike. When you do so, choose a "
        "willing creature who can see or hear you and expend one Superiority Die. That "
        "creature can immediately use its Reaction to make one attack with a weapon or "
        "an Unarmed Strike, adding the Superiority Die to the attack's damage roll on "
        "a hit.",
    )
    # No profile: `extra_attacks` is of the ally's own turn, and no key is an attack
    # on another's, nor the attack given up for it.
    EXPECTATION = {"dealt": lambda at: _strikes(at) - _given_up(at)}

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`Direct`."""
        return (Direct(self.creature, world),)


def _strikes(at: Any) -> float:
    """The ally's Unarmed Strike, 1 and its Strength modifier, with a d8. It holds
    no weapon, is level 1, and has the foe's scores."""
    strength = at.foe_saves["strength"]
    hit = (21 - at.target_ac + strength + 2) / 20
    return float(hit * (1 + strength + 4.5) + 4.5 / 20)


def _given_up(at: Any) -> float:
    """The owner's one attack, with the trial's longsword."""
    hit = (21 - at.target_ac + at.strength + at.proficiency) / 20
    return float(hit * (4.5 + at.strength) + 4.5 / 20)
