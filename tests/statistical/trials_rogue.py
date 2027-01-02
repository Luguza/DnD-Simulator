"""The trials of the Rogue's features."""

from collections.abc import Mapping
from types import MappingProxyType

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.cunning_strike import CunningStrike
from dndsim.features.classes.rogue.poison import Poison
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.steady_aim import SteadyAim
from dndsim.features.classes.rogue.trip import Trip
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.features.classes.rogue.withdraw import Withdraw
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import RAPIER


def _strike(
    effect: type[Feature],
    option: str,
    value: str = "1",
    *,
    attacks: int = 200_000,
    lacks: Mapping[str, str] = MappingProxyType({}),
) -> Trial:
    """An effect of Cunning Strike, added to every Sneak Attack."""
    return Trial(
        effect,
        tables=TABLES,
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
        entries=(Entry(CunningStrike.ID, with_=((option, value),)),),
        beside=(SneakAttack, CunningStrike),
        attacks=attacks,
        lacks=lacks,
    )


TRIALS = (
    Trial(
        SneakAttack,
        tables=TABLES,
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
    ),
    Trial(UncannyDodge, tables=TABLES, abilities={Ability.DEXTERITY: 18}),
    Trial(
        SteadyAim,
        tables=TABLES,
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
        attacks=400_000,
    ),
    _strike(Poison, "poison", lacks={"dealt": "the Sneak Attack die it costs"}),
    _strike(
        Trip,
        "trip",
        # The die it costs and the ally's Advantage nearly cancel.
        attacks=600_000,
    ),
    # To where it stands already: nobody walks in a trial, and the die is paid.
    _strike(Withdraw, "withdraw", "away_from nearest of enemies to 5 ft"),
)
