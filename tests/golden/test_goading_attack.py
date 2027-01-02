"""Goading Attack (XPHB 95): "Add the Superiority Die to the attack's damage roll. The
target must succeed on a Wisdom saving throw or have Disadvantage on attack rolls
against targets other than you until the end of your next turn."

The Battle Master is level 5: +6 with a longsword against AC 15, so a 9 hits, for
1d8 + 3; four d8s; and a DC of 8 + 3 + 3 = 14, which the foe's d20 alone is held to,
on the world's script. The foe has Strength 16 and a longsword too, as good.
"""

import pytest
from battle_master_fixtures import dice, fight, one
from mastery_fixtures import HERO, LATER, at

from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.fighter.battle_master.goading_attack import GoadingAttack
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Outcome
from golden_harness import Strike
from interaction_fixtures import WEAPON
from weapon_fixtures import LONGSWORD


def three(d20: int, wisdom: int = 10) -> tuple[World, Creature, Creature, Creature]:
    ally = one("Ally", cell=2, seat=LATER)
    scores = {Ability.STRENGTH: 16, Ability.WISDOM: wisdom}
    armed = one("Foe", scores=scores, weapon=LONGSWORD)
    world, hero, foe = fight(GoadingAttack, rolls=[d20], allies=[ally], foes=[armed])
    return world, hero, ally, foe


def test_a_failed_save_leaves_disadvantage_against_others(strike: Strike) -> None:
    _, hero, ally, foe = three(13)
    # 5 + 3 = 8, and 4.
    struck = strike(hero, foe, [9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, GoadingAttack.ID: 4}
    assert dice(hero) == 3
    # On every attack, the lower of 9 and 8 misses.
    for _ in range(2):
        assert strike(foe, ally, [9, 8]).outcome is Outcome.MISS
    # One d20 against the Battle Master.
    assert strike(foe, hero, [9, 5]).outcome is Outcome.HIT


@pytest.mark.parametrize(("d20", "wisdom"), [(14, 10), (11, 16)])
def test_a_wisdom_save_of_14_keeps_it_off(
    strike: Strike, d20: int, wisdom: int
) -> None:
    # 14 + 0, or 11 + 3.
    _, hero, ally, foe = three(d20, wisdom)
    strike(hero, foe, [9, 5, 4])
    assert strike(foe, ally, [9, 5]).outcome is Outcome.HIT


def test_until_the_end_of_the_owner_s_next_turn(strike: Strike) -> None:
    world, hero, ally, foe = three(13)
    strike(hero, foe, [9, 5, 4])
    at(world, 1, HERO, TurnPhase.END)
    at(world, 2, HERO)
    assert strike(foe, ally, [9, 8]).outcome is Outcome.MISS
    at(world, 2, HERO, TurnPhase.END)
    assert strike(foe, ally, [9, 5]).outcome is Outcome.HIT


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    _, hero, _, foe = three(14)
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 5, 6, 4, 2])
    assert struck.parts_by_source == {WEAPON: 14, GoadingAttack.ID: 6}


def test_not_when_the_policy_declines(strike: Strike) -> None:
    _, hero, foe = fight(GoadingAttack, entries=[])
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert dice(hero) == 4


def test_the_profile() -> None:
    _, hero, _ = fight(GoadingAttack)
    assert GoadingAttack.DEBUFF_PROFILE is not None
    # 8 + 3 + 3 = 14.
    assert GoadingAttack.DEBUFF_PROFILE.of(GoadingAttack(hero)) == Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=Duration.until_end_of_next_turn_of(HERO),
        save=Save(Ability.WISDOM, 14),
    )
