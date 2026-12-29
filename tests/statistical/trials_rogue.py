"""The trials of the Rogue's features."""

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
    *,
    rounds: int = 10,
    attacks: int = 200_000,
    lacks: str | None = None,
) -> Trial:
    """An effect of Cunning Strike, added to every Sneak Attack."""
    return Trial(
        effect,
        tables=TABLES,
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
        entries=(Entry(CunningStrike.ID, with_=((option, "1"),)),),
        beside=(SneakAttack, CunningStrike),
        rounds=rounds,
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
    _strike(Poison, "poison", lacks="the Sneak Attack die it costs"),
    _strike(
        Trip,
        "trip",
        # The foe never stands, so the longer the fight the less it varies.
        rounds=40,
        attacks=500_000,
        lacks="the Sneak Attack die it costs, and that Prone lasts until its "
        "target stands up, which nobody in a trial does",
    ),
    _strike(Withdraw, "withdraw"),
)
