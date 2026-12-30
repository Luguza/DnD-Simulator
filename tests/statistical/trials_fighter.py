"""The trials of the Fighter's features."""

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.features.classes.fighter.action_surge import ActionSurge
from dndsim.features.classes.fighter.champion.heroic_warrior import HeroicWarrior
from dndsim.features.classes.fighter.champion.improved_critical import (
    ImprovedCritical,
)
from dndsim.features.classes.fighter.extra_attack import ExtraAttack
from dndsim.features.classes.fighter.second_wind import SecondWind
from dndsim.features.classes.fighter.tactical_master import TacticalMaster
from dndsim.features.classes.fighter.two_extra_attacks import TwoExtraAttacks
from dndsim.features.mastery.sap import Sap
from dndsim.rules.enums import Ability
from interaction_fixtures import TABLES
from weapon_fixtures import GREATSWORD, PLATE_ARMOR

STRONG = {Ability.STRENGTH: 18}

TRIALS = (
    Trial(SecondWind, tables=TABLES, abilities=STRONG, weapon=GREATSWORD),
    Trial(
        ActionSurge,
        abilities=STRONG,
        weapon=GREATSWORD,
        beside=(ExtraAttack,),
        # Its one use is the first round's.
        rounds=1,
        attacks=300_000,
    ),
    Trial(ExtraAttack, abilities=STRONG, weapon=GREATSWORD),
    Trial(
        TwoExtraAttacks,
        level=11,
        abilities=STRONG,
        weapon=GREATSWORD,
        beside=(ExtraAttack,),
    ),
    Trial(
        TacticalMaster,
        level=9,
        abilities=STRONG,
        weapon=GREATSWORD,
        # Disadvantage is worth most to an attack that hits half the time.
        armour=PLATE_ARMOR,
        entries=(Entry(TacticalMaster.ID, with_=(("mastery", "sap"),)),),
        beside=(Sap,),
        attacks=400_000,
    ),
    Trial(
        ImprovedCritical,
        level=3,
        abilities=STRONG,
        weapon=GREATSWORD,
        # One d20 in twenty shows it.
        attacks=2_000_000,
    ),
    Trial(
        HeroicWarrior,
        level=10,
        abilities=STRONG,
        weapon=GREATSWORD,
        entries=(Entry("heroic_inspiration.attack"),),
        attacks=400_000,
    ),
)
