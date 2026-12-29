"""Improved Cunning Strike (XPHB 130): "You can use up to two Cunning Strike effects
when you deal Sneak Attack damage, paying the die cost for each effect."

The Rogue is level 11 with Dexterity 16: +3, proficiency +4, DC 8 + 3 + 4 = 15, and
Sneak Attack 6d6 (XPHB Rogue Features table), 4d6 with two effects. Its rapier is +7
for 1d8 + 3, with Advantage. The enemy has AC 15 and +0 on every save.
"""

from collections.abc import Sequence
from typing import Final

from dndsim.apl.apl import Apl, Entry
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.cunning_strike import CunningStrike
from dndsim.features.classes.rogue.improved_cunning_strike import ImprovedCunningStrike
from dndsim.features.classes.rogue.poison import Poison
from dndsim.features.classes.rogue.trip import Trip
from dndsim.features.classes.rogue.withdraw import Withdraw
from dndsim.rules.enums import Condition
from golden_harness import Strike
from interaction_fixtures import SNEAK, WEAPON, Unseen, creature, sneak
from weapon_fixtures import RAPIER

SEAT: Final = InitiativeKey(15, 16, player_character=True, tiebreak=0.5)
EFFECTS: Final[tuple[type[Feature], ...]] = (Poison, Trip, Withdraw)
STRIKES: Final[tuple[type[Feature], ...]] = (CunningStrike, ImprovedCunningStrike)


def fight(
    *chosen: str, saves: Sequence[int] = ()
) -> tuple[World, Creature, Creature, ScriptedRng]:
    rogue = creature("Rogue", dexterity=16, level=11, weapon=RAPIER)
    enemy = creature("Enemy", cell=1)
    rogue.initiative = SEAT
    rng = ScriptedRng(saves)
    world = World(rng=rng)
    world.seat(rogue, "rogues")
    world.seat(enemy, "enemies")
    world.clock.expire_before(TimeKey(1, SEAT, TurnPhase.START))
    rogue.economy.turn_started(rogue.speed_ft)
    sneak(rogue)
    rogue.attach(Unseen(rogue))
    for feature in (*STRIKES, *EFFECTS):
        rogue.attach(feature(rogue))
    away = "away_from nearest of enemies to 60 ft"
    chosen_with = tuple((name, away if name == "withdraw" else "1") for name in chosen)
    row = Entry(CunningStrike.ID, with_=chosen_with)
    params = tuple(param for feature in EFFECTS for param in feature.PARAMS)
    apl = Apl([row], actions=[row.action], params={row.action: params})
    rogue.dispatcher.bind(gate=apl.bind(rogue, world))
    return world, rogue, enemy, rng


def test_two_effects_cost_two_dice(strike: Strike) -> None:
    # 14 + 0 fails the Constitution save against 15, and then the Dexterity one.
    world, rogue, enemy, rng = fight("poison", "trip", saves=[14, 14])
    # max(2, 12) + 7 = 19 hits; rapier 5 + 3 = 8; 4d6: 4 + 5 + 6 + 1 = 16.
    struck = strike(rogue, enemy, [2, 12, 5, 4, 5, 6, 1], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 16}
    assert enemy.conditions == {Condition.POISONED, Condition.PRONE}
    assert rng.exhausted


def test_two_effects_on_a_critical_hit_cost_two_dice_before_the_doubling(
    strike: Strike,
) -> None:
    world, rogue, enemy, _ = fight("poison", "trip", saves=[15, 15])
    # Rapier 2d8 of 1s + 3 = 5; (6 - 2) * 2 = 8d6 of 2s = 16.
    struck = strike(rogue, enemy, [20, 1, 1, 1] + [2] * 8, world=world)
    assert struck.parts_by_source == {WEAPON: 5, SNEAK: 16}
    assert not enemy.conditions


def test_one_effect_costs_one_die(strike: Strike) -> None:
    world, rogue, enemy, _ = fight("trip", saves=[14])
    # 5d6 of 1s.
    struck = strike(rogue, enemy, [2, 12, 5, 1, 1, 1, 1, 1], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 5}
    assert enemy.conditions == {Condition.PRONE}


def test_a_third_effect_is_not_added(strike: Strike) -> None:
    world, rogue, enemy, _ = fight("poison", "trip", "withdraw", saves=[15, 15])
    # 4d6 of 1s, and no step away.
    struck = strike(rogue, enemy, [2, 12, 5, 1, 1, 1, 1], world=world)
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 4}
    assert rogue.distance_to(enemy) == 5
