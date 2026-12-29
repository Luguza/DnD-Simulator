"""The trials of the Barbarian's features."""

from trial import Trial

from dndsim.features.classes.barbarian.rage import Rage
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import BREASTPLATE, GREATSWORD

TRIALS = (
    Trial(
        Rage,
        tables=TABLES,
        abilities={Ability.STRENGTH: 18, Ability.DEXTERITY: 14},
        weapon=GREATSWORD,
        armour=BREASTPLATE,
    ),
)
