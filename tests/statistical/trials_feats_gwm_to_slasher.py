"""The trials of the General feats Great Weapon Master to Slasher."""

from trial import Keen, Trial

from dndsim.features.feats.great_weapon_master import GreatWeaponMaster
from dndsim.features.feats.piercer import Piercer
from dndsim.features.feats.polearm_master import PolearmMaster
from dndsim.features.feats.sharpshooter import Sharpshooter
from dndsim.features.feats.slasher import Slasher
from dndsim.rules.enums import Ability
from weapon_fixtures import GREATSWORD, HALBERD, LONGBOW, PLATE_ARMOR, RAPIER

STRONG = {Ability.STRENGTH: 18}
QUICK = {Ability.DEXTERITY: 18}

TRIALS = (
    Trial(
        GreatWeaponMaster,
        abilities=STRONG,
        weapon=GREATSWORD,
        lacks={"dealt": "Hew's attack after a Critical Hit"},
    ),
    Trial(Piercer, abilities=QUICK, weapon=RAPIER, attacks=500_000),
    Trial(
        PolearmMaster,
        abilities=STRONG,
        weapon=HALBERD,
        lacks={"dealt": "the extra attack's d4 for the weapon's die"},
    ),
    # Beside the foe, which is what it takes the Disadvantage of.
    Trial(Sharpshooter, abilities=QUICK, weapon=LONGBOW, attacks=300_000),
    Trial(
        Slasher,
        abilities=STRONG,
        weapon=GREATSWORD,
        # Disadvantage is worth most to an attack that hits half the time.
        armour=PLATE_ARMOR,
        beside=(Keen,),
        attacks=400_000,
        lacks={
            "taken": "it takes a Critical Hit, where Hamstring's effect takes a hit"
        },
    ),
)
