"""The trials of the Warrior of Mercy's features, each as long as the Focus Points
last."""

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.creatures.stats import UNARMED_STRIKE, UNARMOURED
from dndsim.features.base import Feature
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.mercy.flurry_of_healing_and_harm import (
    FlurryOfHealingAndHarm,
)
from dndsim.features.classes.monk.mercy.hand_of_harm import HandOfHarm
from dndsim.features.classes.monk.mercy.hand_of_healing import HandOfHealing
from dndsim.features.classes.monk.mercy.lay_hand import HealingFlurry, LayHand
from dndsim.features.classes.monk.mercy.physicians_touch import PhysiciansTouch
from dndsim.features.classes.monk.monks_focus import MonksFocus
from dndsim.rules.enums import Ability
from monk_fixtures import MONK_TABLES

SCORES = {Ability.STRENGTH: 18, Ability.WISDOM: 16}


class Strikes(Feature):
    """What a build gives `HealingFlurry` to choose from beside Flurry of Blows, which
    a trial gives only to the Command that offers it."""

    __slots__ = ()

    ID = "trial.healing_flurry_strikes"
    SOURCE_REF = ("trial", "You choose what each Unarmed Strike of it does.")
    PARAMS = FlurryOfBlows.PARAMS

    @classmethod
    def provides(cls) -> frozenset[str]:
        return frozenset({HealingFlurry.ID})


TRIALS = (
    Trial(
        HandOfHarm,
        tables=MONK_TABLES,
        level=3,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        beside=(MonksFocus,),
        rounds=3,
    ),
    Trial(
        HandOfHealing,
        tables=MONK_TABLES,
        level=3,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        entries=(Entry(LayHand.ID),),
        beside=(MonksFocus,),
        rounds=3,
    ),
    Trial(
        PhysiciansTouch,
        tables=MONK_TABLES,
        level=6,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        beside=(MonksFocus, HandOfHarm),
        rounds=6,
    ),
    # A point a round for `LayHand`, and one for the Flurry.
    Trial(
        FlurryOfHealingAndHarm,
        tables=MONK_TABLES,
        level=11,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        entries=(
            Entry(HealingFlurry.ID, with_=(("heals", "2"),)),
            Entry(FlurryOfBlows.ID),
        ),
        beside=(MonksFocus, HandOfHealing, Strikes, FlurryOfBlows),
        rounds=5,
    ),
)
