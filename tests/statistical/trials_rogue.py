"""The trials of the Rogue's features."""

from trial import Trial

from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import RAPIER

TRIALS = (
    Trial(
        SneakAttack,
        tables=TABLES,
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
    ),
    Trial(UncannyDodge, tables=TABLES, abilities={Ability.DEXTERITY: 18}),
)
