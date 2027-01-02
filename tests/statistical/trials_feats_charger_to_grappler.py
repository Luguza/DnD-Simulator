"""The trials of the General feats from Charger to Grappler."""

from dataclasses import replace

from trial import Keen, Trial

from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.feats.crossbow_expert import CrossbowExpert
from dndsim.features.feats.crusher import Crusher
from dndsim.features.feats.grappler import Grappler
from dndsim.rules.enums import Ability
from weapon_fixtures import HAND_CROSSBOW, MAUL

STRONG = {Ability.STRENGTH: 18}

TRIALS = (
    Trial(
        CrossbowExpert,
        abilities={Ability.DEXTERITY: 18},
        weapon=HAND_CROSSBOW,
        attacks=500_000,
    ),
    Trial(
        Crusher,
        abilities=STRONG,
        # Out of the foe's reach, which spares the trial the attacks on the owner.
        weapon=replace(MAUL, reach_ft=10),
        distance_ft=10,
        # No push: the Critical Hits are what is measured, and Advantage is worth
        # most to an attack that hits half the time.
        beside=(Keen,),
        entries=(),
        target_ac=18,
        rounds=40,
        attacks=500_000,
    ),
    Trial(
        Grappler,
        abilities=STRONG,
        weapon=UNARMED_STRIKE,
        attacks=600_000,
        lacks={"taken": "Disadvantage against others than the grappler alone"},
    ),
)
