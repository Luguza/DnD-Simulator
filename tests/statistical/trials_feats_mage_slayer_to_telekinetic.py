"""The trials of the General feats from Mage Slayer to Telekinetic."""

from trial import Trial
from trials_fighting_styles import Shielded

from dndsim.apl.apl import Entry
from dndsim.features.feats.poisoner import Poisoner
from dndsim.features.feats.sentinel import Sentinel
from dndsim.features.feats.shield_master import ShieldMaster
from dndsim.features.feats.telekinetic import Telekinetic
from dndsim.rules.enums import Ability
from weapon_fixtures import RAPIER

TRIALS = (
    Trial(
        Poisoner,
        raised={"Poisoner": Ability.DEXTERITY},
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
        # A dose for each round.
        rounds=3,
        attacks=500_000,
    ),
    Trial(
        Sentinel,
        abilities={Ability.STRENGTH: 18},
        entries=(Entry("opportunity_attack"),),
    ),
    Trial(
        ShieldMaster,
        # A DC its foe fails oftener: only the ally's one attack shows it.
        level=17,
        abilities={Ability.STRENGTH: 20},
        beside=(Shielded,),
        attacks=1_000_000,
    ),
    Trial(
        Telekinetic,
        raised={"Telekinetic": Ability.WISDOM},
        abilities={Ability.WISDOM: 18},
    ),
)
