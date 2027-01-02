"""Vex (XPHB 214): "If you hit a creature with this weapon and deal damage to the
creature, you have Advantage on your next attack roll against that creature before
the end of your next turn."

The hero has Dexterity 16: a rapier at +6 for 1d8 + 3 against AC 15, so an 8 misses
and a 9 hits. Two d20s in a script are a roll with Advantage, the higher counting.
"""

from mastery_fixtures import HERO, at, fighter, seated

from dndsim.core.timeline import Duration, InitiativeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.mastery.vex import Vex
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import Immune
from weapon_fixtures import RAPIER

EARLIER = InitiativeKey(20, 10, player_character=False, tiebreak=0.5)


def fight(*, masters: bool = True) -> tuple[World, Creature, Creature, Creature]:
    """The hero with a foe on either side."""
    hero = fighter("Hero", RAPIER, seat=HERO, dexterity=16, masters=masters)
    one, two = fighter("One", cell=1), fighter("Two", cell=-1)
    hero.attach(Vex(hero))
    return seated([hero], [one, two]), hero, one, two


def test_the_next_attack_roll_has_advantage_and_a_miss_uses_it_up(
    strike: Strike,
) -> None:
    _, hero, one, _ = fight()
    # 5 + 3 = 8.
    assert strike(hero, one, [9, 5]).damage_dealt == 8
    # 8 + 6 = 14 misses, the higher of two and then alone.
    assert strike(hero, one, [2, 8]).outcome is Outcome.MISS
    assert strike(hero, one, [8]).outcome is Outcome.MISS


def test_a_hit_with_the_advantage_vexes_again(strike: Strike) -> None:
    _, hero, one, _ = fight()
    strike(hero, one, [9, 5])
    # The 9 counts: 5 + 3 = 8.
    assert strike(hero, one, [2, 9, 5]).damage_dealt == 8
    assert strike(hero, one, [2, 9, 5]).damage_dealt == 8


def test_two_creatures_are_vexed_apart(strike: Strike) -> None:
    _, hero, one, two = fight()
    strike(hero, one, [9, 5])
    # One d20: the other creature is not vexed yet.
    strike(hero, two, [9, 5])
    assert strike(hero, one, [2, 8]).outcome is Outcome.MISS
    assert strike(hero, two, [2, 8]).outcome is Outcome.MISS


def test_it_ends_with_the_hero_s_next_turn(strike: Strike) -> None:
    world, hero, one, _ = fight()
    strike(hero, one, [9, 5])
    at(world, 2, HERO)
    assert len(hero.effects) == 1
    at(world, 2, HERO, TurnPhase.END)
    assert strike(hero, one, [8]).outcome is Outcome.MISS


def test_the_next_turn_may_be_this_round_s(strike: Strike) -> None:
    world, hero, one, _ = fight()
    at(world, 2, EARLIER)
    strike(hero, one, [9, 5])
    at(world, 2, HERO)
    assert len(hero.effects) == 1
    at(world, 2, HERO, TurnPhase.END)
    assert len(hero.effects) == 0


def test_no_vex_after_a_miss_unmastered_or_with_no_damage(strike: Strike) -> None:
    _, hero, one, _ = fight()
    strike(hero, one, [8])
    one.attach(Immune(one, DamageType.PIERCING))
    assert strike(hero, one, [9, 5]).damage_dealt == 0
    assert strike(hero, one, [8]).outcome is Outcome.MISS
    _, hero, one, _ = fight(masters=False)
    strike(hero, one, [9, 5])
    assert strike(hero, one, [8]).outcome is Outcome.MISS


def test_the_profile() -> None:
    assert Vex.BUFF_PROFILE is not None
    vex = Vex(fighter("Hero", RAPIER, seat=HERO))
    assert Vex.BUFF_PROFILE.of(vex) == Perturbation(
        advantage=True, duration=Duration.until_end_of_next_turn_of(HERO)
    )
