"""Hand of Healing (XPHB 104). `lay_hand.py` is its Commands, and
`healing_touch.py` what one use does."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.martial_arts_column import martial_arts_dice
from dndsim.features.classes.monk.mercy.healing_touch import HealingTouch
from dndsim.features.classes.monk.mercy.lay_hand import HealingFlurry, LayHand
from dndsim.features.classes.monk.mercy.physicians_touch import CURED
from dndsim.features.params import Param

__all__ = ["HandOfHealing"]


class HandOfHealing(Feature):
    """Offers `LayHand` and, with Flurry of Blows, `HealingFlurry`."""

    __slots__ = ("dice",)

    ID = LayHand.ID
    CLASS = "Monk"
    SUBCLASS = "Mercy"
    LEVEL = 3
    COMMANDS: ClassVar[tuple[str, ...]] = (LayHand.ID, HealingFlurry.ID)
    PARAMS = (
        Param(
            "patient",
            "whom to heal: the first of these within 5 feet that needs it",
            selects=True,
            default="allies",
        ),
        Param(
            "down",
            "whether an ally at 0 hit points comes before all others, `allies` being "
            "those that stand",
            default="True",
        ),
        Param(
            "own",
            "whether you come before them, after them or not at all",
            options=("first", "last", "never"),
            default="last",
        ),
        Param(
            "cure",
            "with Physician's Touch, the condition to end if there are several",
            options=tuple(CURED),
            default="paralyzed",
        ),
        Param(
            "heals",
            "how many strikes of the Flurry of Blows to replace; more than one takes "
            "Flurry of Healing and Harm",
            default="1",
        ),
    )
    SOURCE_REF = (
        "XPHB 104",
        "As a Magic action, you can expend 1 Focus Point to touch a creature and "
        "restore a number of Hit Points equal to a roll of your Martial Arts die plus "
        "your Wisdom modifier. When you use your Flurry of Blows, you can replace one "
        "of the Unarmed Strikes with a use of this feature without expending a Focus "
        "Point for the healing.",
    )
    # No profile: no key is healing.
    EXPECTATION = {
        # 1d6, 1d8 from level 5 and 1d10 from 11, a round, for the one attack of the
        # action, of 1 and Strength.
        "healed": lambda at: 3.5 + (at.level >= 5) + (at.level >= 11) + at.wisdom,
        "dealt": lambda at: (
            -(21 - at.target_ac + at.strength + at.proficiency) / 20 * (1 + at.strength)
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = martial_arts_dice(tables, owner)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both."""
        me = self.creature
        touch = HealingTouch(me, world, self.dice)
        held = (f for f in me.dispatcher.sources() if isinstance(f, FlurryOfBlows))
        return (LayHand(touch), *(HealingFlurry(flurry, touch) for flurry in held))
