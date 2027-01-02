"""The trials of Combat Superiority and the maneuvers on the owner's own attack.

A greatsword, whose dice are d6s, so that a Superiority Die is a stream of its own.
"""

from collections.abc import Mapping
from types import MappingProxyType

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    CombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.disarming_attack import (
    DisarmingAttack,
)
from dndsim.features.classes.fighter.battle_master.distracting_strike import (
    DistractingStrike,
)
from dndsim.features.classes.fighter.battle_master.goading_attack import (
    GoadingAttack,
)
from dndsim.features.classes.fighter.battle_master.improved_combat_superiority import (
    ImprovedCombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.maneuvering_attack import (
    ManeuveringAttack,
)
from dndsim.features.classes.fighter.battle_master.menacing_attack import (
    MenacingAttack,
)
from dndsim.features.classes.fighter.battle_master.precision_attack import (
    PrecisionAttack,
)
from dndsim.features.classes.fighter.battle_master.pushing_attack import (
    PushingAttack,
)
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.rules.enums import Ability
from weapon_fixtures import GREATSWORD

SCORES = {Ability.STRENGTH: 18}
DICE = 4
"""How many rounds the four dice of levels 3 to 6 last, at one a round."""
DIE = {"dealt": "the Superiority Die on the hit"}


def _maneuver(
    maneuver: type[Feature],
    *,
    attacks: int = 200_000,
    entries: tuple[Entry, ...] | None = None,
    lacks: Mapping[str, str] = MappingProxyType({}),
) -> Trial:
    """A maneuver on every attack that can have it."""
    return Trial(
        maneuver,
        abilities=SCORES,
        weapon=GREATSWORD,
        entries=entries,
        beside=(CombatSuperiority,),
        rounds=DICE,
        attacks=attacks,
        lacks=lacks,
    )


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
    _maneuver(DisarmingAttack),
    # Only the ally's one attack shows the profile.
    _maneuver(
        DistractingStrike, attacks=1_000_000, lacks={"turns": "one attack ends it"}
    ),
    _maneuver(
        GoadingAttack,
        attacks=400_000,
        lacks={**DIE, "taken": "the foe's attacks on the owner are spared"},
    ),
    _maneuver(ManeuveringAttack),
    _maneuver(MenacingAttack, attacks=400_000, lacks=DIE),
    _maneuver(PrecisionAttack, attacks=600_000),
    # The save is made, and nobody is moved out of the owner's reach.
    _maneuver(
        PushingAttack, entries=(Entry(PushingAttack.ID, with_=(("feet", "0"),)),)
    ),
    # Only the ally's one attack shows the profile.
    _maneuver(TripAttack, attacks=1_000_000),
)
