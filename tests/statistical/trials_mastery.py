"""The trials of the weapon mastery properties."""

from trial import Trial

from dndsim.features.mastery.graze import Graze
from dndsim.features.mastery.sap import Sap
from dndsim.features.mastery.topple import Topple
from dndsim.features.mastery.vex import Vex
from dndsim.rules.enums import Ability
from weapon_fixtures import GREATSWORD, LONGSWORD, MAUL, PLATE_ARMOR, RAPIER

TRIALS = (
    Trial(Graze, abilities={Ability.STRENGTH: 18}, weapon=GREATSWORD),
    Trial(
        Sap,
        abilities={Ability.STRENGTH: 18},
        weapon=LONGSWORD,
        # Disadvantage is worth most to an attack that hits half the time.
        armour=PLATE_ARMOR,
        attacks=400_000,
    ),
    Trial(
        Topple,
        # A DC its foe fails oftener: only the ally's one attack shows it.
        level=17,
        abilities={Ability.STRENGTH: 20},
        weapon=MAUL,
        attacks=600_000,
    ),
    # The Critical Hits are the few to wait for.
    Trial(Vex, abilities={Ability.DEXTERITY: 18}, weapon=RAPIER, attacks=1_000_000),
)
