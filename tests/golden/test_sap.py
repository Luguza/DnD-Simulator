"""Sap (XPHB 214): "If you hit a creature with this weapon, that creature has
Disadvantage on its next attack roll before the start of your next turn."

The wielders have Strength 16: a longsword at +6 for 1d8 + 3 against AC 15, so an 8
misses and a 9 hits. The foe's rapier is +3, so a 12 hits, for 1d8. Two d20s in its
script are a roll with Disadvantage, the lower counting.
"""

import pytest
from mastery_fixtures import FOES, HERO, LATER, at, fighter, seated

from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.mastery.sap import Sap
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from weapon_fixtures import LONGSWORD, RAPIER


def fight(*, masters: bool = True) -> tuple[World, Creature, Creature, Creature]:
    """The hero, the second wielder, and the foe between them."""
    hero = fighter("Hero", LONGSWORD, seat=HERO, strength=16, masters=masters)
    other = fighter("Other", LONGSWORD, seat=LATER, cell=2, strength=16)
    foe = fighter("Foe", RAPIER, cell=1)
    for one in (hero, other):
        one.attach(Sap(one))
    return seated([hero, other], [foe]), hero, other, foe


@pytest.mark.parametrize(("faces", "dealt"), [([20, 11], 0), ([20, 12, 4], 4)])
def test_the_next_attack_roll_alone_has_disadvantage(
    strike: Strike, faces: list[int], dealt: int
) -> None:
    _, hero, other, foe = fight()
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    # Against anybody, and used up whether it misses (11 + 3 = 14) or hits
    # (12 + 3 = 15) for 4 + 0.
    assert strike(foe, other, faces).damage_dealt == dealt
    # One d20: 12 + 3 = 15 hits, for 4 + 0.
    assert strike(foe, hero, [12, 4]).damage_dealt == 4


def test_no_disadvantage_after_a_miss_or_unmastered(strike: Strike) -> None:
    _, hero, _, foe = fight()
    strike(hero, foe, [8])
    assert strike(foe, hero, [12, 4]).outcome is Outcome.HIT
    _, hero, _, foe = fight(masters=False)
    strike(hero, foe, [9, 5])
    assert strike(foe, hero, [12, 4]).outcome is Outcome.HIT


def test_it_ends_as_the_wielder_s_next_turn_starts(strike: Strike) -> None:
    world, hero, _, foe = fight()
    strike(hero, foe, [9, 5])
    at(world, 1, LATER, TurnPhase.END)
    assert len(foe.effects) == 1
    at(world, 2, HERO)
    assert len(foe.effects) == 0
    assert strike(foe, hero, [12, 4]).outcome is Outcome.HIT


def test_two_wielders_sap_one_attack_roll(strike: Strike) -> None:
    _, hero, other, foe = fight()
    strike(hero, foe, [9, 5])
    strike(other, foe, [9, 5])
    assert strike(foe, hero, [20, 11]).outcome is Outcome.MISS
    assert strike(foe, hero, [12, 4]).outcome is Outcome.HIT


def test_a_second_wielder_s_shorter_sap_leaves_the_first_s(strike: Strike) -> None:
    world, hero, other, foe = fight()
    strike(hero, foe, [9, 5])
    # On the foe's turn, so the other's lasts until later this round.
    at(world, 1, FOES)
    strike(other, foe, [9, 5])
    at(world, 1, LATER)
    assert strike(foe, hero, [20, 11]).outcome is Outcome.MISS


def test_the_profile() -> None:
    assert Sap.DEBUFF_PROFILE is not None
    sap = Sap(fighter("Hero", LONGSWORD, seat=HERO))
    assert Sap.DEBUFF_PROFILE.of(sap) == Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
