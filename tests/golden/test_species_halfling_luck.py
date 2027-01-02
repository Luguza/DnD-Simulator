"""Luck (XPHB 193): "When you roll a 1 on the d20 of a D20 Test, you can reroll the die,
and you must use the new roll."

The Halfling is level 5 with Strength 16: a longsword at +6 for 1d8 + 3 against AC 15,
so an 8 misses and a 9 hits. Its other scores are 10.
"""

import pytest
from gate_fixtures import arm, hero_of
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.engine.dying import death_save
from dndsim.engine.saves import saving_throw
from dndsim.engine.turn import roll_initiative
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.features.species.halfling.luck import Luck
from dndsim.features.species.human.resourceful import Resourceful
from dndsim.rules.enums import Ability, Outcome
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import Hindered, Unseen, dummy
from weapon_fixtures import LONGSWORD


def halfling() -> Creature:
    hero = hero_of(5, strength=16, weapon=LONGSWORD)
    hero.attach(Luck(hero))
    return hero


@pytest.mark.parametrize(
    ("faces", "outcome", "dealt"),
    [
        # Rerolled as 9: 4 + 3. As 8, a miss. As 20, 4 + 5 + 3. A second 1 stands, and
        # a 2 is not rerolled.
        ([1, 9, 4], Outcome.HIT, 7),
        ([1, 8], Outcome.MISS, 0),
        ([1, 20, 4, 5], Outcome.CRITICAL_HIT, 12),
        ([1, 1], Outcome.CRITICAL_MISS, 0),
        ([2], Outcome.MISS, 0),
    ],
)
def test_an_attack_roll(
    strike: Strike, faces: list[int], outcome: Outcome, dealt: int
) -> None:
    struck = strike(halfling(), dummy(), faces)
    assert (struck.outcome, struck.damage_dealt) == (outcome, dealt)


def test_of_two_d20s_the_one_that_shows_a_1(strike: Strike) -> None:
    hero = halfling()
    hero.attach(Hindered(hero))
    # Disadvantage uses the 1, which is rerolled as 10; the lower is now the 9, which
    # hits for 4 + 3.
    assert strike(hero, dummy(), [1, 9, 10, 4]).damage_dealt == 7
    hero = halfling()
    hero.attach(Unseen(hero))
    # Advantage would use the 5, which misses. The 1 is rerolled as 9, now the higher:
    # 9 + 6 = 15 hits for 4 + 3.
    assert strike(hero, dummy(), [1, 5, 9, 4]).damage_dealt == 7


def test_a_saving_throw_and_a_check(scripted_rng: ScriptedRngFactory) -> None:
    hero = halfling()
    wisdom = Ability.WISDOM
    # 1, rerolled as 12, for a modifier of 0.
    assert (
        saving_throw(hero, ability=wisdom, dc=12, rng=scripted_rng([1, 12])).total == 12
    )
    check = ability_check(
        hero, wisdom, skill="perception", dc=12, rng=scripted_rng([1, 12])
    )
    assert check.total == 12


def test_a_death_saving_throw(scripted_rng: ScriptedRngFactory) -> None:
    hero = halfling()
    hero.hp = 0
    # A 1 would be two failures; rerolled as 10 it is a success.
    result = death_save(hero, rng=scripted_rng([1, 10]))
    assert (result.successes, result.failures) == (1, 0)


def test_initiative(scripted_rng: ScriptedRngFactory) -> None:
    # 1, rerolled as 14, for a modifier of 0; the last is the tiebreak's.
    assert roll_initiative(halfling(), rng=scripted_rng([1, 14, 5])).initiative == 14


def test_before_heroic_inspiration_is_expended(strike: Strike) -> None:
    hero, foe = hero_of(5, strength=16, weapon=LONGSWORD), dummy()
    world = seated([hero], [foe])
    arm(hero, world, [Entry("heroic_inspiration.attack")], Resourceful, Luck)
    # The 1 becomes a 9, which hits for 4 + 3: no Inspiration is needed.
    assert strike(hero, foe, [1, 9, 4]).damage_dealt == 7
    assert any(isinstance(effect, HeroicInspiration) for effect in hero.effects)
    # The 1 becomes an 8, which misses, and the Inspiration makes it a 9.
    assert strike(hero, foe, [1, 8, 9, 4]).damage_dealt == 7
    assert not any(isinstance(effect, HeroicInspiration) for effect in hero.effects)
