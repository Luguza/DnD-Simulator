"""The trials of the Warrior of Shadow's features."""

from trial import Trial

from dndsim.creatures.stats import UNARMED_STRIKE, UNARMOURED
from dndsim.features.classes.monk.monks_focus import MonksFocus
from dndsim.features.classes.monk.shadow.improved_shadow_step import (
    ImprovedShadowStep,
)
from dndsim.rules.enums import Ability
from monk_fixtures import MONK_TABLES

TRIALS = (
    Trial(
        ImprovedShadowStep,
        tables=MONK_TABLES,
        level=11,
        abilities={Ability.STRENGTH: 18},
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        beside=(MonksFocus,),
        lacks={"dealt": "the strike's Advantage, which no other attack has"},
    ),
)
