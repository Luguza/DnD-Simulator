"""The trials of the Monk's features. None wears armor, which they ask of it."""

from typing import Any

from trial import Trial

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, UNARMOURED
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.bonus_unarmed_strike import BonusUnarmedStrike
from dndsim.features.classes.monk.deflect_attacks import DeflectAttacks
from dndsim.features.classes.monk.dexterous_attacks import DexterousAttacks
from dndsim.features.classes.monk.extra_attack import ExtraAttack
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.heightened_focus import HeightenedFocus
from dndsim.features.classes.monk.martial_arts_die import MartialArtsDie
from dndsim.features.classes.monk.monks_focus import MonksFocus
from dndsim.features.classes.monk.patient_defense import FocusedDefense, PatientDefense
from dndsim.features.classes.monk.staggered import Exposed, Staggered
from dndsim.features.classes.monk.stunning_strike import StunningStrike
from dndsim.features.classes.monk.unarmored_defense import UnarmoredDefense
from dndsim.rules.enums import Ability
from monk_fixtures import MONK_TABLES
from weapon_fixtures import SHORTSWORD

STRONG = {Ability.STRENGTH: 18}
QUICK = {Ability.DEXTERITY: 18, Ability.WISDOM: 16}


class ThirdStrike(Feature):
    """What a build gives Flurry of Blows to choose from beside Heightened Focus,
    which a trial gives only to the feature that offers it."""

    __slots__ = ()

    ID = "trial.third_strike"
    SOURCE_REF = ("trial", "You choose what a third Unarmed Strike does.")
    PARAMS = HeightenedFocus.PARAMS

    @classmethod
    def provides(cls) -> frozenset[str]:
        return FlurryOfBlows.provides()


class Spared(Feature):
    """Shows the trial, on its owner and for no time at all, what Stunning Strike
    leaves on a foe that saves. Its profile is what a failed save does, and is not
    compared while the foe has only this; its `EXPECTATION` counts both."""

    __slots__ = ()

    ID = "trial.spared"
    SOURCE_REF = ("trial", "You know what a successful save leaves.")

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        for effect in (Staggered(owner), Exposed(owner)):
            owner.effects.apply(effect)
            owner.effects.remove(effect)


def _monk(feature: type[Feature], **how: Any) -> Trial:
    return Trial(feature, tables=MONK_TABLES, armour=UNARMOURED, **how)


TRIALS = (
    _monk(BonusUnarmedStrike, abilities=STRONG, weapon=UNARMED_STRIKE),
    _monk(MartialArtsDie, abilities=STRONG, weapon=UNARMED_STRIKE),
    _monk(DexterousAttacks, abilities=QUICK, weapon=UNARMED_STRIKE),
    _monk(UnarmoredDefense, abilities=QUICK, weapon=SHORTSWORD, attacks=400_000),
    _monk(ExtraAttack, abilities=QUICK, weapon=SHORTSWORD),
    # Each as long as the Focus Points last, at one a round.
    _monk(
        FlurryOfBlows,
        abilities=STRONG,
        weapon=UNARMED_STRIKE,
        beside=(MonksFocus,),
        rounds=5,
    ),
    _monk(
        HeightenedFocus,
        level=10,
        abilities=STRONG,
        weapon=UNARMED_STRIKE,
        beside=(MonksFocus, FlurryOfBlows, ThirdStrike),
    ),
    _monk(
        PatientDefense,
        abilities=QUICK,
        weapon=SHORTSWORD,
        entries=(Entry(FocusedDefense.ID),),
        beside=(MonksFocus,),
        rounds=5,
    ),
    _monk(
        DeflectAttacks,
        abilities=QUICK,
        weapon=SHORTSWORD,
        beside=(MonksFocus,),
        rounds=5,
    ),
    _monk(
        StunningStrike,
        abilities=QUICK,
        weapon=SHORTSWORD,
        beside=(MonksFocus, Spared),
        rounds=5,
        attacks=1_600_000,
    ),
)
