"""The trials of the Barbarian's features."""

from trial import Trial

from dndsim.creatures.stats import UNARMOURED
from dndsim.features.classes.barbarian.berserker.frenzy import Frenzy
from dndsim.features.classes.barbarian.berserker.retaliation import Retaliation
from dndsim.features.classes.barbarian.brutal_strike import BrutalStrike
from dndsim.features.classes.barbarian.extra_attack import ExtraAttack
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.reckless_attack import RecklessAttack
from dndsim.features.classes.barbarian.unarmored_defense import UnarmoredDefense
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import BREASTPLATE, GREATSWORD

STRONG = {Ability.STRENGTH: 18, Ability.DEXTERITY: 14}

TRIALS = (
    Trial(
        Rage,
        tables=TABLES,
        abilities=STRONG,
        weapon=GREATSWORD,
        armour=BREASTPLATE,
    ),
    Trial(
        UnarmoredDefense,
        abilities={Ability.DEXTERITY: 14, Ability.CONSTITUTION: 16},
        armour=UNARMOURED,
        attacks=300_000,
    ),
    Trial(
        RecklessAttack,
        abilities=STRONG,
        weapon=GREATSWORD,
        armour=BREASTPLATE,
        attacks=300_000,
    ),
    Trial(ExtraAttack, abilities=STRONG, weapon=GREATSWORD),
    Trial(
        BrutalStrike,
        level=9,
        abilities=STRONG,
        weapon=GREATSWORD,
        beside=(RecklessAttack,),
        # Hit nearly always, the d10 is most of the difference.
        target_ac=10,
    ),
    Trial(
        Frenzy,
        tables=TABLES,
        abilities=STRONG,
        weapon=GREATSWORD,
        beside=(Rage, RecklessAttack),
    ),
    Trial(
        Retaliation,
        level=10,
        abilities=STRONG,
        weapon=GREATSWORD,
        armour=BREASTPLATE,
    ),
)
