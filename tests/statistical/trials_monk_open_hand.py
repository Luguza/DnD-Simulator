"""The trials of the Warrior of the Open Hand's features."""

from trial import Trial

from dndsim.creatures.stats import UNARMED_STRIKE, UNARMOURED
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.monks_focus import MonksFocus
from dndsim.features.classes.monk.open_hand.open_hand_technique import (
    OpenHandTechnique,
)
from dndsim.features.classes.monk.open_hand.wholeness_of_body import WholenessOfBody
from dndsim.rules.enums import Ability
from monk_fixtures import MONK_TABLES

SCORES = {Ability.STRENGTH: 18, Ability.WISDOM: 16}

TRIALS = (
    # As long as the Focus Points last, at one a round.
    Trial(
        OpenHandTechnique,
        tables=MONK_TABLES,
        level=3,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        beside=(MonksFocus, FlurryOfBlows),
        rounds=3,
        attacks=600_000,
    ),
    Trial(
        WholenessOfBody,
        tables=MONK_TABLES,
        level=6,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
    ),
)
