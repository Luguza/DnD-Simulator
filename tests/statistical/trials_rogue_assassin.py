"""The trials of the Assassin's features."""

from trial import Trial

from dndsim.features.classes.rogue.assassin.assassinate import Assassinate
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import RAPIER

TRIALS = (
    Trial(
        Assassinate,
        tables=TABLES,
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
        beside=(SneakAttack,),
        # A round with it, and one without.
        rounds=2,
        attacks=400_000,
        lacks={"dealt": "the extra damage of the first round's Sneak Attack"},
    ),
)
