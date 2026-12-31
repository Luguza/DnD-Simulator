"""The trials of the maneuvers that are Commands or Reactions."""

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.bait_and_switch import BaitAndSwitch
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    CombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.commanders_strike import (
    CommandersStrike,
)
from dndsim.features.classes.fighter.battle_master.evasive_footwork import (
    EvasiveFootwork,
)
from dndsim.features.classes.fighter.battle_master.feinting_attack import FeintingAttack
from dndsim.features.classes.fighter.battle_master.parry import Parry
from dndsim.features.classes.fighter.battle_master.riposte import Riposte
from dndsim.rules.enums import Ability
from weapon_fixtures import GREATSWORD, LONGSWORD

SCORES = {Ability.STRENGTH: 18}
DICE = 4
"""How many rounds the four dice of levels 3 to 6 last, at one a round."""

BESIDE: tuple[type[Feature], ...] = (CombatSuperiority,)

TRIALS = (
    Trial(
        BaitAndSwitch,
        abilities=SCORES,
        # What the owner alone holds is read as an aura, over the ally as well.
        entries=(Entry(BaitAndSwitch.ID, with_=(("gains", "other"),)),),
        beside=BESIDE,
        rounds=DICE,
        # On the ally's square: at any other from which the owner reaches the foe,
        # the ally is 10 feet away. The two are of one size, so nothing else moves.
        distance_ft=-5,
    ),
    Trial(
        CommandersStrike,
        # A weak owner, whose attack is worth much less than the ally's.
        weapon=LONGSWORD,
        beside=BESIDE,
        rounds=DICE,
        attacks=600_000,
    ),
    Trial(EvasiveFootwork, abilities=SCORES, beside=BESIDE, rounds=DICE),
    Trial(
        # A greatsword, whose dice are d6s, so that the d8 is a stream of its own.
        FeintingAttack,
        abilities=SCORES,
        weapon=GREATSWORD,
        beside=BESIDE,
        rounds=DICE,
    ),
    Trial(Parry, abilities=SCORES, beside=BESIDE, rounds=DICE),
    Trial(
        Riposte,
        abilities=SCORES,
        weapon=GREATSWORD,
        beside=BESIDE,
        rounds=DICE,
        attacks=1_200_000,
    ),
)
