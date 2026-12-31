"""Improved Combat Superiority (XPHB 94): "Your Superiority Die becomes a d10."

The Battle Master is level 10: proficiency +4, a longsword at +7 against AC 15 for
1d8 + 3, and five Superiority Dice. A 10 is a face no d8 has.
"""

from battle_master_fixtures import battle_master, dice, fight

from dndsim.core.dice import Dice
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    CombatSuperiority,
    superiority_die,
)
from dndsim.features.classes.fighter.battle_master.improved_combat_superiority import (
    ImprovedCombatSuperiority,
)
from dndsim.features.classes.fighter.battle_master.trip_attack import TripAttack
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from interaction_fixtures import WEAPON


def test_the_die_of_a_maneuver_is_a_d10(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, rolls=[20], hero=battle_master(level=10))
    # 9 + 7 = 16 hits: 5 + 3 = 8, and 10.
    struck = strike(hero, foe, [9, 5, 10])
    assert struck.parts_by_source == {WEAPON: 8, TripAttack.ID: 10}
    # Five from level 7, less one.
    assert dice(hero) == 4


def test_a_critical_hit_doubles_the_d10(strike: Strike) -> None:
    _, hero, foe = fight(TripAttack, rolls=[20], hero=battle_master(level=10))
    # 5 + 6 + 3 = 14, and 10 + 9 = 19.
    struck = strike(hero, foe, [20, 5, 6, 10, 9])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 14, TripAttack.ID: 19}


def test_in_whichever_order_a_build_names_them() -> None:
    hero = battle_master(level=10)
    hero.attach(ImprovedCombatSuperiority(hero))
    hero.attach(CombatSuperiority(hero))
    assert superiority_die(hero) == Dice(1, 10)
    # Four, and one more from level 7: 4 + 1 = 5.
    assert dice(hero) == 5
