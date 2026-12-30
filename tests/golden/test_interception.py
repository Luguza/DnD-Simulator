"""Interception (XPHB 209): "When a creature you can see hits another creature
within 5 feet of you with an attack roll, you can take a Reaction to reduce the
damage dealt to the target by 1d10 plus your Proficiency Bonus. You must be holding a
Shield or a Simple or Martial weapon to use this Reaction."

The guard is level 5 (proficiency +3). The foe has Strength 16 and a greatsword: +6
against AC 15, so a 9 hits, for 2d6 + 3; the d10 is rolled after its damage. It
stands within 5 feet of the guard and of the guard's ally, who are side by side.
"""

import pytest
from mastery_fixtures import HERO, LATER, fighter, give, seated

from dndsim.conditions.invisible import Invisible
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.features.feats.interception import Interception
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import ActionCost, Outcome
from golden_harness import Strike
from interaction_fixtures import Graze
from weapon_fixtures import GREATSWORD, LONGSWORD


def fight(
    *, armed: bool = True, shield: bool = False, declines: bool = False, cell: int = 0
) -> tuple[Creature, Creature, Creature]:
    """The guard, its ally and the foe."""
    held = (LONGSWORD,) if armed else ()
    guard = fighter("Guard", *held, seat=HERO, cell=cell)
    guard.shield = shield
    ally = fighter("Ally", seat=LATER, cell=1)
    foe = fighter("Foe", GREATSWORD, strength=16)
    foe.position = Cell(1, 1)
    give(guard, seated([guard, ally], [foe]), Interception, declines=declines)
    return guard, ally, foe


@pytest.mark.parametrize(
    ("dice", "dealt"),
    [
        ([5, 4, 6], 3),  # 5 + 4 + 3 = 12, less 6 + 3
        ([1, 1, 10], 0),  # 1 + 1 + 3 = 5, less 10 + 3, is no healing
    ],
)
def test_a_hit_on_an_ally_deals_less(
    strike: Strike, dice: list[int], dealt: int
) -> None:
    guard, ally, foe = fight()
    assert strike(foe, ally, [9, *dice]).damage_dealt == dealt
    assert not guard.economy.can_spend(ActionCost.REACTION)


def test_a_critical_hit_does_not_double_the_reduction(strike: Strike) -> None:
    _, ally, foe = fight()
    # 4d6, 6 + 6 + 5 + 5, + 3 = 25, less 1 + 3: 21.
    assert strike(foe, ally, [20, 6, 6, 5, 5, 1]).damage_dealt == 21


def test_one_reaction_answers_one_hit(strike: Strike) -> None:
    guard, ally, foe = fight()
    strike(foe, ally, [9, 5, 4, 6])
    # 5 + 4 + 3 = 12, whole.
    assert strike(foe, ally, [9, 5, 4]).damage_dealt == 12
    guard.economy.turn_started(30)
    # 12 less 2 + 3 = 7.
    assert strike(foe, ally, [9, 5, 4, 2]).damage_dealt == 7


def test_a_shield_alone_will_do_and_empty_hands_will_not(strike: Strike) -> None:
    _, ally, foe = fight(armed=False, shield=True)
    # 12 less 6 + 3 = 3.
    assert strike(foe, ally, [9, 5, 4, 6]).damage_dealt == 3
    guard, ally, foe = fight(armed=False)
    # 5 + 4 + 3 = 12.
    assert strike(foe, ally, [9, 5, 4]).damage_dealt == 12
    assert guard.economy.can_spend(ActionCost.REACTION)


def test_not_10_feet_away_nor_when_not_wanted(strike: Strike) -> None:
    for guard, ally, foe in (fight(cell=-1), fight(declines=True)):
        # 5 + 4 + 3 = 12.
        assert strike(foe, ally, [9, 5, 4]).damage_dealt == 12
        assert guard.economy.can_spend(ActionCost.REACTION)


def test_not_a_hit_on_the_guard_itself(strike: Strike) -> None:
    guard, _, foe = fight()
    # 5 + 4 + 3 = 12.
    assert strike(foe, guard, [9, 5, 4]).damage_dealt == 12


def test_not_a_hit_by_a_foe_it_cannot_see(strike: Strike) -> None:
    guard, ally, foe = fight()
    foe.effects.apply(Invisible(foe))
    # Advantage, for the ally cannot see it either: 9 + 6 = 15 hits, for
    # 5 + 4 + 3 = 12.
    assert strike(foe, ally, [2, 9, 5, 4]).damage_dealt == 12
    assert guard.economy.can_spend(ActionCost.REACTION)


def test_not_the_damage_of_a_miss(strike: Strike) -> None:
    guard, ally, foe = fight()
    foe.attach(Graze(foe))
    # 8 + 6 = 14 misses, and the miss's flat 3 is dealt whole.
    struck = strike(foe, ally, [8])
    assert struck.outcome is Outcome.MISS
    assert struck.damage_dealt == 3
    assert guard.economy.can_spend(ActionCost.REACTION)


def test_the_profile() -> None:
    guard, _, _ = fight()
    # 1d10 and the Proficiency Bonus, +3 at level 5, off one ally within 5 feet.
    assert Interception.BUFF_PROFILE.of(Interception(guard)) == Perturbation(
        damage_taken=Reduced(Amount("1d10", 3)),
        targets="allies.within(5)",
        max_targets=1,
    )
