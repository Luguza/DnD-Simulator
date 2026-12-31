"""The trials of Combat Superiority and the maneuvers on the owner's own attack.

A greatsword, whose dice are d6s, so that a Superiority Die is a stream of its own.
"""

from trial import Trial

from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    CombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.improved_combat_superiority import (
    ImprovedCombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.rules.enums import Ability
from weapon_fixtures import GREATSWORD

SCORES = {Ability.STRENGTH: 18}
DICE = 4
"""How many rounds the four dice of levels 3 to 6 last, at one a round."""

TRIALS = (
    Trial(
        ImprovedCombatSuperiority,
        level=10,
        abilities=SCORES,
        weapon=GREATSWORD,
        beside=(CombatSuperiority, TripAttack),
        rounds=5,
        attacks=1_500_000,
    ),
    Trial(
        TripAttack,
        abilities=SCORES,
        weapon=GREATSWORD,
        beside=(CombatSuperiority,),
        rounds=DICE,
        # Only the ally's one attack shows the profile.
        attacks=1_000_000,
    ),
)
