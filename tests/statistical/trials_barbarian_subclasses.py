"""The trials of the features of the Barbarian's subclasses."""

from dataclasses import replace

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.wild_heart.rage_of_the_wilds import (
    RageOfTheWilds,
)
from dndsim.features.classes.barbarian.world_tree.battering_roots import BatteringRoots
from dndsim.features.classes.barbarian.world_tree.branches_of_the_tree import (
    BranchesOfTheTree,
)
from dndsim.features.classes.barbarian.zealot.divine_fury import DivineFury
from dndsim.features.classes.barbarian.zealot.warrior_of_the_gods import (
    WarriorOfTheGods,
)
from dndsim.features.classes.barbarian.zealot.zealous_presence import ZealousPresence
from dndsim.features.mastery.topple import Topple
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import BREASTPLATE, GREATSWORD


class BearRage(Rage):
    """Rage entered with the Bear. A trial's entry may carry only the parameters
    of the feature that offers its action, and `animal` is a rider's."""

    __slots__ = ()

    ID = "trial.bear_rage"
    PARAMS = (replace(RageOfTheWilds.PARAMS[0], default="bear"),)


SCORES = {Ability.STRENGTH: 18, Ability.DEXTERITY: 14}

TRIALS = (
    Trial(
        RageOfTheWilds,
        tables=TABLES,
        abilities=SCORES,
        weapon=GREATSWORD,
        armour=BREASTPLATE,
        entries=(),
        beside=(BearRage,),
    ),
    Trial(
        BranchesOfTheTree,
        tables=TABLES,
        level=6,
        abilities=SCORES,
        weapon=GREATSWORD,
        armour=BREASTPLATE,
        beside=(Rage,),
    ),
    Trial(
        BatteringRoots,
        # A DC its foe fails oftener: only the ally's one attack shows it.
        level=17,
        abilities={Ability.STRENGTH: 20},
        weapon=GREATSWORD,
        entries=(Entry(BatteringRoots.ID, with_=(("mastery", "topple"),)),),
        beside=(Topple,),
        attacks=800_000,
    ),
    Trial(
        DivineFury,
        tables=TABLES,
        abilities=SCORES,
        weapon=GREATSWORD,
        armour=BREASTPLATE,
        beside=(Rage,),
    ),
    Trial(WarriorOfTheGods, abilities=SCORES, weapon=GREATSWORD),
    Trial(
        ZealousPresence,
        level=10,
        abilities=SCORES,
        weapon=GREATSWORD,
        # Its one use is the first round's.
        rounds=1,
        attacks=400_000,
    ),
)
