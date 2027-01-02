"""Menacing Attack (XPHB 95): "Add the Superiority Die to the attack's damage roll. The
target must succeed on a Wisdom saving throw or have the Frightened condition until the
end of your next turn."

The Battle Master is level 5: +6 with a longsword against AC 15, so a 9 hits, for
1d8 + 3; four d8s; and a DC of 8 + 3 + 3 = 14, which the foe's d20 alone is held to,
on the world's script.
"""

import pytest
from battle_master_fixtures import dice, fight, one
from mastery_fixtures import HERO, at

from dndsim.core.timeline import Duration, TurnPhase
from dndsim.features.classes.fighter.battle_master.menacing_attack import (
    MenacingAttack,
)
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Condition, Outcome
from golden_harness import Strike
from interaction_fixtures import WEAPON
from weapon_fixtures import LONGSWORD


@pytest.mark.parametrize(
    ("d20", "wisdom", "afraid"),
    # The last is 11 + 3 = 14.
    [(13, 10, True), (14, 10, False), (11, 16, False)],
)
def test_a_hit_has_the_die_and_a_wisdom_save_against_14(
    strike: Strike, d20: int, wisdom: int, afraid: bool
) -> None:
    wise = one("Foe", scores={Ability.WISDOM: wisdom})
    _, hero, foe = fight(MenacingAttack, rolls=[d20], foes=[wise])
    # 5 + 3 = 8, and 4.
    struck = strike(hero, foe, [9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, MenacingAttack.ID: 4}
    assert foe.has_condition(Condition.FRIGHTENED) is afraid
    assert dice(hero) == 3


def test_it_is_the_battle_master_it_fears(strike: Strike) -> None:
    armed = one("Foe", scores={Ability.STRENGTH: 16}, weapon=LONGSWORD)
    _, hero, foe = fight(MenacingAttack, rolls=[13], foes=[armed])
    strike(hero, foe, [9, 5, 4])
    # With the source in sight, the lower of 9 and 8 misses: 8 + 6 = 14.
    assert strike(foe, hero, [9, 8]).outcome is Outcome.MISS


def test_until_the_end_of_the_owner_s_next_turn(strike: Strike) -> None:
    world, hero, foe = fight(MenacingAttack, rolls=[13])
    strike(hero, foe, [9, 5, 4])
    at(world, 1, HERO, TurnPhase.END)
    at(world, 2, HERO)
    assert foe.has_condition(Condition.FRIGHTENED)
    at(world, 2, HERO, TurnPhase.END)
    assert not foe.has_condition(Condition.FRIGHTENED)


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    _, hero, foe = fight(MenacingAttack, rolls=[14])
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 5, 6, 4, 2])
    assert struck.parts_by_source == {WEAPON: 14, MenacingAttack.ID: 6}


def test_not_when_the_policy_declines(strike: Strike) -> None:
    _, hero, foe = fight(MenacingAttack, entries=[])
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert dice(hero) == 4


def test_the_profile() -> None:
    _, hero, _ = fight(MenacingAttack)
    assert MenacingAttack.DEBUFF_PROFILE is not None
    # 8 + 3 + 3 = 14.
    assert MenacingAttack.DEBUFF_PROFILE.of(MenacingAttack(hero)) == Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.until_end_of_next_turn_of(HERO),
        save=Save(Ability.WISDOM, 14),
    )
