"""Bait and Switch, a Battle Master maneuver (XPHB 94). `switch_places.py` is its
Command."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.timeline import Duration, TimeKey
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    superiority_die,
)
from dndsim.features.classes.fighter.battle_master.switch_places import SwitchPlaces
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount

__all__ = ["BaitAndSwitch"]


class BaitAndSwitch(Feature):
    """Offers `SwitchPlaces`. `used_on` is the turn it was last taken on."""

    __slots__ = ("used_on",)

    ID = SwitchPlaces.ID
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (ID,)
    PARAMS = (
        Param(
            "creature",
            "whom to switch places with: the first ally within 5 feet",
            selects=True,
            default="allies",
        ),
        Param(
            "gains",
            "who gains the bonus to AC",
            options=("you", "other"),
            default="you",
        ),
    )
    SOURCE_REF = (
        "XPHB 94",
        "When you're within 5 feet of a creature on your turn, you can expend one "
        "Superiority Die and switch places with that creature, provided you spend at "
        "least 5 feet of movement and the creature is willing and doesn't have the "
        "Incapacitated condition. This movement doesn't provoke Opportunity Attacks. "
        "Roll the Superiority Die. Until the start of your next turn, you or the other "
        "creature (your choice) gains a bonus to AC equal to the number rolled.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "once a turn, though the text sets no limit: it takes no action, and no "
        "policy can read that it was used, so one would switch until the dice are "
        "gone (AGAIN)",
        "two of different sizes only trade the low corners of their spaces, and do "
        "not switch when that does not fit, instead of choosing among the spaces that "
        "would: no `Param` names a square (SQUARE)",
    )
    # The owner or the ally. No key says where a creature stands.
    BUFF_PROFILE = Perturbation(
        target_ac=lambda f: Amount(superiority_die(f.creature)),
        targets="allies.within(5)",
        max_targets=1,
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # 1d8 of the d20's faces fewer hit in each of the foe's two attacks on the
        # one that gains it. The 20 still does, so no Critical Hit is lost.
        "taken": lambda at: -2 * 4.5 / 20 * (3.5 * at.foe_dice + at.foe_flat),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.used_on: TimeKey | None = None

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """`SwitchPlaces`."""
        return (SwitchPlaces(self.creature, world, self),)
