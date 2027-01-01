"""The trials of the Warrior of the Elements' features."""

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.creatures.stats import UNARMED_STRIKE, UNARMOURED
from dndsim.features.classes.monk.elements.attuned import STRIKES
from dndsim.features.classes.monk.elements.elemental_attunement import (
    ElementalAttunement,
)
from dndsim.features.classes.monk.elements.elemental_burst import ElementalBurst
from dndsim.features.classes.monk.monks_focus import MonksFocus
from dndsim.rules.enums import Ability
from monk_fixtures import MONK_TABLES

SCORES = {Ability.STRENGTH: 18, Ability.WISDOM: 16}

TRIALS = (
    Trial(
        ElementalAttunement,
        tables=MONK_TABLES,
        level=3,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        # Toward the owner, whom the foe stands beside: nobody moves.
        entries=(
            Entry(ElementalAttunement.ID),
            Entry(STRIKES, with_=(("way", "toward"),)),
        ),
        beside=(MonksFocus,),
    ),
    # Six Focus Points, two a round.
    Trial(
        ElementalBurst,
        tables=MONK_TABLES,
        level=6,
        abilities=SCORES,
        weapon=UNARMED_STRIKE,
        armour=UNARMOURED,
        beside=(MonksFocus,),
        rounds=3,
    ),
)
