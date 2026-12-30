"""Remarkable Athlete (XPHB 96): "Thanks to your athleticism, you have Advantage on
Initiative rolls and Strength (Athletics) checks. In addition, immediately after you
score a Critical Hit, you can move up to half your Speed without provoking Opportunity
Attacks."

The Fighter is level 5 with Strength 16: a greatsword at +6 for 2d6 + 3 against AC 15,
and a Speed of 30 feet, half of which is 15. The foe stands 5 feet away.
"""

import pytest
from gate_fixtures import Watch, arm, hero_of
from mastery_fixtures import FOES, at, seated

from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.d20 import ability_check
from dndsim.engine.turn import roll_initiative
from dndsim.engine.world import World
from dndsim.features.classes.fighter.champion.remarkable_athlete import (
    RemarkableAthlete,
)
from dndsim.features.classes.rogue.aiming import Planted
from dndsim.rules.enums import Ability
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import dummy
from weapon_fixtures import GREATSWORD

AWAY = "away_from nearest of enemies to 60 ft"


def fight(where: str | None = AWAY) -> tuple[World, Creature, Creature, Watch]:
    """The Fighter's turn; after a Critical Hit its policy walks `where`."""
    hero, foe = hero_of(5, strength=16, weapon=GREATSWORD), dummy()
    foe.initiative = FOES
    watch = Watch(foe)
    foe.attach(watch)
    world = seated([hero], [foe], ScriptedRng([]))
    with_ = () if where is None else (("walk", where),)
    entries = [Entry(RemarkableAthlete.ID, with_=with_)]
    arm(hero, world, entries, RemarkableAthlete)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe, watch


def test_initiative_has_advantage(scripted_rng: ScriptedRngFactory) -> None:
    _, hero, _, _ = fight()
    # The higher of 5 and 14, + 0; the last face is the tiebreak.
    rng = scripted_rng([5, 14, 1])
    assert roll_initiative(hero, rng=rng).initiative == 14
    assert rng.exhausted


@pytest.mark.parametrize(
    ("ability", "skill", "faces", "total"),
    [
        # The higher of 5 and 14, + 3.
        (Ability.STRENGTH, "athletics", (5, 14), 17),
        # One d20: 5 + 0, and 5 + 3.
        (Ability.DEXTERITY, "athletics", (5,), 5),
        (Ability.STRENGTH, "intimidation", (5,), 8),
        (Ability.DEXTERITY, "acrobatics", (5,), 5),
    ],
)
def test_strength_athletics_checks_have_advantage(
    scripted_rng: ScriptedRngFactory,
    ability: Ability,
    skill: str,
    faces: tuple[int, ...],
    total: int,
) -> None:
    _, hero, _, _ = fight()
    rng = scripted_rng(faces)
    assert ability_check(hero, ability, skill=skill, dc=15, rng=rng).total == total
    assert rng.exhausted


def test_a_walk_after_a_critical_hit(strike: Strike) -> None:
    _, hero, foe, watch = fight()
    # 1 + 2 + 3 + 4 + 3 = 13.
    assert strike(hero, foe, [20, 1, 2, 3, 4]).damage_dealt == 13
    # 5 + 15 = 20 feet away, nobody provoked, and the turn's 30 feet left.
    assert hero.distance_to(foe) == 20
    assert watch.offers == 0
    assert hero.economy.movement_ft == 30


def test_on_another_s_turn_too(strike: Strike) -> None:
    world, hero, foe, _ = fight()
    at(world, 1, FOES)
    strike(hero, foe, [20, 1, 2, 3, 4], opportunity=True)
    # 5 + 15.
    assert hero.distance_to(foe) == 20


@pytest.mark.parametrize("faces", [(19, 1, 2), (2,)])
def test_none_after_any_other_attack(strike: Strike, faces: tuple[int, ...]) -> None:
    _, hero, foe, _ = fight()
    # A hit, and 2 + 6 = 8, a miss: 5 feet away still.
    strike(hero, foe, list(faces))
    assert hero.distance_to(foe) == 5


@pytest.mark.parametrize("where", ["hold", None])
def test_it_can_stay(strike: Strike, where: str | None) -> None:
    _, hero, foe, _ = fight(where)
    # Written or by default: 5 feet away still.
    strike(hero, foe, [20, 1, 2, 3, 4])
    assert hero.distance_to(foe) == 5


def test_at_speed_0_it_walks_nowhere(strike: Strike) -> None:
    _, hero, foe, _ = fight()
    hero.effects.apply(Planted(hero, duration=Duration.until_end_of_current_turn()))
    # Half of 0 feet.
    strike(hero, foe, [20, 1, 2, 3, 4])
    assert hero.distance_to(foe) == 5
