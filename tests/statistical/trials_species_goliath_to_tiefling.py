"""The trials of the traits of the Goliath, Halfling, Human, Orc and Tiefling."""

from typing import Any

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.base import Feature
from dndsim.features.species.goliath.fires_burn import FiresBurn
from dndsim.features.species.goliath.frosts_chill import FrostsChill
from dndsim.features.species.goliath.giant_ancestry import GiantAncestry
from dndsim.features.species.goliath.hills_tumble import HillsTumble
from dndsim.features.species.goliath.stones_endurance import StonesEndurance
from dndsim.features.species.goliath.storms_thunder import StormsThunder
from dndsim.features.species.halfling.luck import Luck
from dndsim.features.species.human.resourceful import Resourceful
from dndsim.features.species.tiefling.fiendish_legacy import FiendishLegacy
from dndsim.rules.enums import Ability, DamageType

STRONG = {Ability.STRENGTH: 18, Ability.CONSTITUTION: 16}


def _boon(feature: type[Feature], **how: Any) -> Trial:
    """As long as the three uses of level 5 last, at one a round."""
    return Trial(
        feature,
        lineage=feature.LINEAGES[0],
        abilities=STRONG,
        beside=(GiantAncestry,),
        rounds=3,
        **how,
    )


TRIALS = (
    _boon(FiresBurn),
    _boon(FrostsChill),
    _boon(HillsTumble, attacks=1_200_000),
    _boon(StonesEndurance),
    _boon(StormsThunder),
    # Only 1 attack in 20 is made again: what hits more shows it in fewer.
    Trial(Luck, abilities=STRONG, target_ac=10, attacks=2_500_000),
    Trial(
        Resourceful,
        abilities=STRONG,
        entries=(Entry("heroic_inspiration.attack"),),
        rounds=2,
        attacks=600_000,
    ),
    Trial(FiendishLegacy, lineage="Infernal", foe_type=DamageType.FIRE),
)
