"""The trials of the Psi Warrior's features."""

from trial import Trial

from dndsim.features.classes.fighter.psi_warrior.guarded_mind import GuardedMind
from dndsim.features.classes.fighter.psi_warrior.protective_field import (
    ProtectiveField,
)
from dndsim.features.classes.fighter.psi_warrior.psionic_power import PsionicPower
from dndsim.features.classes.fighter.psi_warrior.psionic_strike import PsionicStrike
from dndsim.features.classes.fighter.psi_warrior.telekinetic_thrust import (
    TelekineticThrust,
)
from dndsim.rules.enums import Ability, DamageType
from interaction_fixtures import TABLES
from weapon_fixtures import BREASTPLATE, GREATSWORD

SCORES = {Ability.STRENGTH: 18, Ability.INTELLIGENCE: 16}
DICE = 6
"""How many rounds the six dice of levels 5 to 8 last, at one a round."""

TRIALS = (
    Trial(
        ProtectiveField,
        tables=TABLES,
        abilities=SCORES,
        weapon=GREATSWORD,
        armour=BREASTPLATE,
        beside=(PsionicPower,),
        rounds=DICE,
    ),
    Trial(
        PsionicStrike,
        tables=TABLES,
        abilities=SCORES,
        weapon=GREATSWORD,
        beside=(PsionicPower,),
        rounds=DICE,
    ),
    Trial(
        TelekineticThrust,
        tables=TABLES,
        # A DC its foe fails oftener: only the ally's one attack shows it.
        level=17,
        abilities={Ability.STRENGTH: 20, Ability.INTELLIGENCE: 20},
        weapon=GREATSWORD,
        beside=(PsionicPower, PsionicStrike),
        attacks=600_000,
    ),
    Trial(
        GuardedMind,
        level=10,
        abilities=SCORES,
        weapon=GREATSWORD,
        foe_type=DamageType.PSYCHIC,
    ),
)
