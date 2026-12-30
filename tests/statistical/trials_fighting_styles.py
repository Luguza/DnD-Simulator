"""The trials of the Fighting Style feats, and of Savage Attacker and Tavern
Brawler."""

from trial import Trial

from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.archery import Archery
from dndsim.features.feats.defense import Defense
from dndsim.features.feats.dueling import Dueling
from dndsim.features.feats.great_weapon_fighting import GreatWeaponFighting
from dndsim.features.feats.interception import Interception
from dndsim.features.feats.protection import Protection
from dndsim.features.feats.savage_attacker import SavageAttacker
from dndsim.features.feats.tavern_brawler import TavernBrawler
from dndsim.features.feats.thrown_weapon_fighting import ThrownWeaponFighting
from dndsim.features.feats.unarmed_fighting import UnarmedFighting
from dndsim.rules.enums import Ability
from weapon_fixtures import GREATSWORD, HANDAXE, LONGBOW, LONGSWORD

STRONG = {Ability.STRENGTH: 18}

BEHIND_THE_ALLY = -10
"""Feet from the foe on the ally's side, which is 5 from the ally: the foe
reaches the ally alone, and the owner nobody."""


class Shielded(Feature):
    """Puts a Shield in the owner's hand, which a `Trial` has no field for."""

    __slots__ = ()

    ID = "trial.shielded"
    SOURCE_REF = ("XPHB 219", "Shield: +2 Armor Class while it is held.")

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.shield = True


TRIALS = (
    Trial(
        Archery,
        abilities={Ability.DEXTERITY: 18},
        weapon=LONGBOW,
        distance_ft=30,
        attacks=700_000,
    ),
    Trial(Defense, attacks=1_000_000),
    Trial(Dueling, abilities=STRONG, weapon=LONGSWORD),
    Trial(GreatWeaponFighting, abilities=STRONG, weapon=GREATSWORD),
    Trial(Interception, distance_ft=BEHIND_THE_ALLY),
    Trial(Protection, distance_ft=BEHIND_THE_ALLY, beside=(Shielded,)),
    Trial(SavageAttacker, abilities=STRONG, weapon=GREATSWORD, attacks=400_000),
    Trial(TavernBrawler, abilities=STRONG, weapon=UNARMED_STRIKE),
    # It leaves the hand, so a fight is one throw long.
    Trial(
        ThrownWeaponFighting,
        abilities=STRONG,
        weapon=HANDAXE,
        distance_ft=20,
        rounds=1,
    ),
    Trial(UnarmedFighting, abilities=STRONG, weapon=UNARMED_STRIKE),
)
