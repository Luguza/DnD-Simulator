"""Zealous Presence (XPHB 57). `battle_cry.py` is its Commands and what they
leave."""

from collections.abc import Sequence
from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.zealot.battle_cry import (
    BattleCry,
    RestoreBattleCry,
)
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["ZealousPresence"]

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class ZealousPresence(Feature):
    """The one use, `BattleCry`, which spends it, and `RestoreBattleCry`."""

    __slots__ = ()

    ID = BattleCry.ID
    CLASS = "Barbarian"
    SUBCLASS = "Zealot"
    LEVEL = 10
    COMMANDS: ClassVar[tuple[str, ...]] = (BattleCry.ID, RestoreBattleCry.ID)
    PARAMS = (
        Param(
            "creatures",
            "who is emboldened: the first ten within 60 feet",
            selects=True,
            default="allies",
        ),
    )
    SOURCE_REF = (
        "XPHB 57",
        "As a Bonus Action, you unleash a battle cry infused with divine energy. Up "
        "to ten other creatures of your choice within 60 feet of you gain Advantage "
        "on attack rolls and saving throws until the start of your next turn. Once "
        "you use this feature, you can't use it again until you finish a Long Rest "
        "unless you expend a use of your Rage (no action required) to restore your "
        "use of it.",
    )
    # Never the owner. No key is Advantage on saving throws.
    BUFF_PROFILE = Perturbation(
        advantage=True,
        targets="allies.within(60)",
        max_targets=10,
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {"dealt": lambda at: _gain(at) / at.rounds}

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(ResourceSpec(self.ID, "Zealous Presence", 1, _RECOVERY))

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both."""
        return (BattleCry(self.creature), RestoreBattleCry(self.creature))


def _gain(at: Any) -> float:
    """What Advantage adds to the ally's one attack, with the foe's bonus and
    dice: h - h * h more hits, and 39/400 for 1/20 of its Critical Hits' second
    dice."""
    hit, dice = (21 - at.target_ac + at.foe_to_hit) / 20, 3.5 * at.foe_dice
    return float((dice + at.foe_flat) * hit * (1 - hit) + dice * 19 / 400)
