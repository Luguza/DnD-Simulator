"""Defensive Duelist (XPHB 203): "Parry. If you're holding a Finesse weapon and another
creature hits you with a melee attack, you can take a Reaction to add your Proficiency
Bonus to your Armor Class, potentially causing the attack to miss you. You gain this
bonus to your AC against melee attacks until the start of your next turn."

Everybody is level 5, with a Proficiency Bonus of +3. The duelist has AC 15, so 18 with
the bonus. The foe has Strength and Dexterity 16: +6, so a 9 to an 11 hits AC 15 and not
18, and a 12 hits both. Its longsword deals 1d8 + 3.
"""

import pytest
from mastery_fixtures import FOES, HERO, LATER, at, fighter, give, seated

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.world import World
from dndsim.features.feats.defensive_duelist import DefensiveDuelist
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, Outcome
from golden_harness import Strike
from weapon_fixtures import DAGGER, LONGBOW, LONGSWORD, RAPIER


def fight(
    *held: Weapon,
    wields: Weapon = LONGSWORD,
    cell: int = 1,
    declines: bool = False,
    regardless: bool = False,
) -> tuple[World, Creature, Creature]:
    """The duelist, with a rapier unless told otherwise, and the foe on its turn."""
    hero = fighter("Hero", *(held or (RAPIER,)), seat=HERO)
    foe = fighter("Foe", wields, strength=16, dexterity=16, cell=cell)
    world = seated([hero], [foe])
    give(hero, world, DefensiveDuelist, declines=declines, regardless=regardless)
    at(world, 1, FOES)
    return world, hero, foe


def ready(hero: Creature) -> bool:
    """Whether it still has its Reaction."""
    return hero.economy.can_spend(ActionCost.REACTION)


@pytest.mark.parametrize("natural", [9, 11])
def test_the_bonus_turns_a_hit(strike: Strike, natural: int) -> None:
    _, hero, foe = fight()
    # 9 + 6 = 15 and 11 + 6 = 17, under 15 + 3 = 18.
    struck = strike(foe, hero, [natural])
    assert (struck.outcome, struck.damage_dealt) == (Outcome.MISS, 0)
    assert not ready(hero)


def test_it_lasts_until_the_start_of_the_next_turn(strike: Strike) -> None:
    world, hero, foe = fight()
    strike(foe, hero, [9])
    # 11 + 6 = 17 misses AC 18, and 12 + 6 = 18 hits, for 5 + 3 = 8.
    assert strike(foe, hero, [11]).outcome is Outcome.MISS
    assert strike(foe, hero, [12, 5]).damage_dealt == 8
    at(world, 1, LATER)
    assert strike(foe, hero, [11]).outcome is Outcome.MISS
    at(world, 2, HERO)
    # The Reaction is still spent here, so nothing starts it again: 9 + 6 = 15 hits
    # AC 15, for 5 + 3 = 8.
    assert not ready(hero)
    assert strike(foe, hero, [9, 5]).damage_dealt == 8


def test_the_lasting_bonus_is_against_melee_attacks(strike: Strike) -> None:
    world, hero, foe = fight()
    archer = fighter("Archer", LONGBOW, dexterity=16, cell=4)
    world.seat(archer, "foes")
    strike(foe, hero, [9])
    # 9 + 6 = 15 hits AC 15, for 5 + 3 = 8.
    assert strike(archer, hero, [9, 5], world=world).damage_dealt == 8


@pytest.mark.parametrize(
    ("faces", "dealt"),
    [
        ([12, 5], 8),  # 12 + 6 = 18 hits AC 18 too: 5 + 3
        ([20, 5, 6], 14),  # a natural 20 hits any AC: 5 + 6 + 3
    ],
)
def test_it_is_kept_for_a_hit_it_can_turn(
    strike: Strike, faces: list[int], dealt: int
) -> None:
    _, hero, foe = fight()
    assert strike(foe, hero, faces).damage_dealt == dealt
    assert ready(hero)


def test_or_taken_for_the_attacks_to_come(strike: Strike) -> None:
    _, hero, foe = fight(regardless=True)
    # 12 + 6 = 18 hits AC 18, for 5 + 3 = 8; then 11 + 6 = 17 misses it.
    assert strike(foe, hero, [12, 5]).damage_dealt == 8
    assert not ready(hero)
    assert strike(foe, hero, [11]).outcome is Outcome.MISS


def test_a_finesse_weapon_in_the_other_hand_will_do(strike: Strike) -> None:
    _, hero, foe = fight(LONGSWORD, DAGGER)
    # 9 + 6 = 15, under 18.
    assert strike(foe, hero, [9]).outcome is Outcome.MISS


def test_nothing_without_a_finesse_weapon(strike: Strike) -> None:
    _, hero, foe = fight(LONGSWORD)
    # 9 + 6 = 15 hits, for 5 + 3 = 8.
    assert strike(foe, hero, [9, 5]).damage_dealt == 8
    assert ready(hero)


def test_nothing_against_a_ranged_attack(strike: Strike) -> None:
    world, hero, foe = fight(wields=LONGBOW, cell=4)
    # The bow's 1d8: 5 + 3 = 8.
    assert strike(foe, hero, [9, 5], world=world).damage_dealt == 8
    assert ready(hero)


def test_it_can_be_declined(strike: Strike) -> None:
    _, hero, foe = fight(declines=True)
    # 5 + 3 = 8.
    assert strike(foe, hero, [9, 5]).damage_dealt == 8
    assert ready(hero)


def test_the_profile() -> None:
    _, hero, _ = fight()
    # The Proficiency Bonus.
    assert DefensiveDuelist.BUFF_PROFILE.of(DefensiveDuelist(hero)) == Perturbation(
        target_ac=3, duration=Duration.until_start_of_next_turn_of(HERO)
    )
