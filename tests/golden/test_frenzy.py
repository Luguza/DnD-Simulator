"""Frenzy (XPHB 54): "If you use Reckless Attack while your Rage is active, you deal
extra damage to the first target you hit on your turn with a Strength-based attack. To
determine the extra damage, roll a number of d6s equal to your Rage Damage bonus, and
add them together."

The Barbarian has Strength 16 (+3) and Dexterity 18 (+4). At level 5 its greatsword is
+6 for 2d6 + 3 against AC 15, so an 8 misses and a 9 hits, and Rage Damage is +2; at
level 9, +7 and +3. Reckless Attack's Advantage is two d20s.
"""

from mastery_fixtures import FOES, HERO, at, seated

from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.berserker.frenzy import Frenzy
from dndsim.features.classes.barbarian.reckless_attack import RecklessAttack
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from interaction_fixtures import RAGING, WEAPON, Policy, Resists, creature, rage
from weapon_fixtures import GREATSWORD, RAPIER

FRENZY = Frenzy.ID


def fight(
    *, level: int = 5, enraged: bool = True, reckless: bool = True
) -> tuple[World, Creature, Creature]:
    """The Barbarian's turn in round 1."""
    hero = creature(
        "Barbarian",
        strength=16,
        dexterity=18,
        ac=None,
        level=level,
        weapon=GREATSWORD,
    )
    foe = creature("Foe", cell=1, hp=100)
    hero.initiative, foe.initiative = HERO, FOES
    world = seated([hero], [foe])
    if enraged:
        rage(hero)
    hero.dispatcher.bind(gate=Policy(allows=reckless))
    hero.attach(Frenzy(hero))
    hero.attach(RecklessAttack(hero))
    return world, hero, foe


def test_the_first_hit_of_a_turn_deals_the_rage_damage_in_d6s(strike: Strike) -> None:
    world, hero, foe = fight()
    # 4 + 5 + 3 = 12, Rage's 2, and 2d6: 3 + 6 = 9.
    struck = strike(hero, foe, [2, 9, 4, 5, 3, 6])
    assert struck.parts_by_source == {WEAPON: 12, RAGING: 2, FRENZY: 9}
    assert struck.damage_dealt == 23
    # Not the second: 1 + 1 + 3 = 5.
    second = strike(hero, foe, [2, 9, 1, 1])
    assert second.parts_by_source == {WEAPON: 5, RAGING: 2}
    # Nor one on another's turn.
    at(world, 1, FOES)
    off_turn = strike(hero, foe, [2, 9, 1, 1])
    assert off_turn.parts_by_source == {WEAPON: 5, RAGING: 2}
    # And the first of the next turn, 2d6: 1 + 1 = 2.
    at(world, 2, HERO)
    again = strike(hero, foe, [2, 9, 1, 1, 1, 1])
    assert again.parts_by_source == {WEAPON: 5, RAGING: 2, FRENZY: 2}


def test_a_critical_hit_doubles_them(strike: Strike) -> None:
    _, hero, foe = fight()
    # 4d6 of 1s + 3 = 7; Rage's 2; 4d6 of 2s = 8.
    struck = strike(hero, foe, [3, 20, 1, 1, 1, 1, 2, 2, 2, 2])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 7, RAGING: 2, FRENZY: 8}


def test_level_9_is_three_d6s(strike: Strike) -> None:
    _, hero, foe = fight(level=9)
    # 1 + 1 + 3 = 5, Rage's 3, and 1 + 2 + 3 = 6.
    struck = strike(hero, foe, [2, 8, 1, 1, 1, 2, 3])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 3, FRENZY: 6}


def test_a_miss_leaves_it_for_the_next_hit(strike: Strike) -> None:
    _, hero, foe = fight()
    # 8 + 6 = 14 misses. Then 5, 2, and 3 + 6 = 9.
    assert strike(hero, foe, [2, 8]).outcome is Outcome.MISS
    struck = strike(hero, foe, [2, 9, 1, 1, 3, 6])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2, FRENZY: 9}


def test_a_dexterity_hit_neither_has_it_nor_uses_it(strike: Strike) -> None:
    _, hero, foe = fight()
    # One d20: 8 + 4 + 3 = 15 hits for 5 + 4 = 9.
    rapier = strike(hero, foe, [8, 5], weapon=RAPIER)
    assert rapier.parts_by_source == {WEAPON: 9}
    # "the first target you hit [...] with a Strength-based attack": 3 + 6 = 9.
    struck = strike(hero, foe, [2, 9, 1, 1, 3, 6])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2, FRENZY: 9}


def test_the_damage_is_the_weapon_s_type(strike: Strike) -> None:
    _, hero, foe = fight()
    foe.attach(Resists(foe, GREATSWORD.damage_type))
    # 12 + 2 + 9 = 23 Slashing, halved whole: 11.
    assert strike(hero, foe, [2, 9, 4, 5, 3, 6]).damage_dealt == 11


def test_nothing_without_reckless_attack_or_without_a_rage(strike: Strike) -> None:
    # One d20; 1 + 1 + 3 = 5 and Rage's 2.
    _, hero, foe = fight(reckless=False)
    struck = strike(hero, foe, [9, 1, 1])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2}
    # Two; 5 alone.
    _, hero, foe = fight(enraged=False)
    assert strike(hero, foe, [2, 9, 1, 1]).parts_by_source == {WEAPON: 5}


def test_a_rage_entered_after_reckless_attack_is_too_late(strike: Strike) -> None:
    _, hero, foe = fight(enraged=False)
    # 8 + 6 = 14 misses; no Rage was active as Reckless Attack was used.
    strike(hero, foe, [2, 8])
    rage(hero)
    struck = strike(hero, foe, [2, 9, 1, 1])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 2}
