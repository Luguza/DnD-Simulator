"""The trials of Defensive Duelist, Durable, Healer, Heavy Armor Master and Lucky.
Alert, Athlete, Chef and Inspiring Leader show in none."""

from trial import Trial

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import hit_point_dice
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.defensive_duelist import DefensiveDuelist
from dndsim.features.feats.durable import Durable
from dndsim.features.feats.healer import Healer
from dndsim.features.feats.heavy_armor_master import HeavyArmorMaster
from dndsim.features.feats.lucky import Lucky
from dndsim.rules.enums import Ability
from weapon_fixtures import PLATE_ARMOR, RAPIER

STRONG = {Ability.STRENGTH: 18}


class Hardy(Feature):
    """A d10 Hit Point Die for each level, to put `beside` what spends them."""

    __slots__ = ()

    ID = "trial.hardy"
    SOURCE_REF = ("trial", "You have a d10 Hit Point Die for each of your levels.")

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.resources.add(hit_point_dice(Dice(1, 10)))


TRIALS = (
    # At a level whose bonus turns enough hits to count.
    Trial(
        DefensiveDuelist,
        level=17,
        abilities={Ability.DEXTERITY: 18},
        weapon=RAPIER,
        attacks=1_200_000,
    ),
    # As long as the five dice last, at one a round.
    Trial(Durable, abilities=STRONG, beside=(Hardy,), rounds=5),
    Trial(Healer, abilities=STRONG, beside=(Hardy,), rounds=5),
    Trial(HeavyArmorMaster, abilities=STRONG, armour=PLATE_ARMOR),
    # Its three points are the first round's.
    Trial(Lucky, abilities=STRONG, rounds=1, attacks=500_000),
)
