"""Open Hand Technique (XPHB 107): "Whenever you hit a creature with an attack granted
by your Flurry of Blows, you can impose one of the following effects on that target.
Addle. The target can't make Opportunity Attacks until the start of its next turn. Push.
The target must succeed on a Strength saving throw or be pushed up to 15 feet away from
you. Topple. The target must succeed on a Dexterity saving throw or have the Prone
condition."

The Monk of `monk_fixtures.py` hits AC 15 with a 12, for 1, and has a DC of 8 + 2 + 3 =
13. The foe has Strength 14, +2, and Dexterity 8, -1; its saves are on the world's
script. Heightened Focus makes each Flurry three strikes.
"""

from collections.abc import Iterable

import pytest
from gate_fixtures import Watch

from dndsim.actions.move import Retreat
from dndsim.apl.apl import Entry
from dndsim.conditions.prone import Prone
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.world import World
from dndsim.features.classes.monk.bonus_unarmed_strike import BonusUnarmedStrike
from dndsim.features.classes.monk.flurry_of_blows import FlurryOfBlows
from dndsim.features.classes.monk.heightened_focus import HeightenedFocus
from dndsim.features.classes.monk.open_hand.open_hand_technique import (
    OpenHandTechnique,
)
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Condition
from golden_harness import Strike
from monk_fixtures import HERO, begin, fight, monk, one, take

FLURRY = FlurryOfBlows.ID
PRONE = Condition.PRONE


def flurrying(
    effect: str = "topple", rolls: Iterable[int] = (), *, feet: str = "15"
) -> tuple[World, Creature, Creature]:
    with_ = (("effect", effect), ("feet", feet))
    return fight(
        FlurryOfBlows,
        HeightenedFocus,
        BonusUnarmedStrike,
        OpenHandTechnique,
        hero=monk(level=5),
        foes=[one("Foe", scores={Ability.STRENGTH: 14, Ability.DEXTERITY: 8})],
        entries=[Entry(OpenHandTechnique.ID, with_=with_)],
        rolls=rolls,
    )


def test_topple() -> None:
    # 13 - 1 = 12 fails.
    world, hero, foe = flurrying(rolls=[13])
    # The strikes after it have Advantage, and force no save.
    take(world, hero, FLURRY, [12, 2, 12, 3, 12])
    assert foe.has_condition(PRONE)
    # 60 - 1 - 1 - 1.
    assert foe.hp == 57


def test_a_save_on_every_hit_of_the_flurry() -> None:
    # 14 - 1 = 13 succeeds, twice; the third strike's fails.
    world, hero, foe = flurrying(rolls=[14, 14, 1])
    take(world, hero, FLURRY, [12, 12, 12])
    assert foe.has_condition(PRONE)


@pytest.mark.parametrize(
    ("save", "feet", "to"),
    [
        (10, "15", 4),  # 10 + 2 = 12 fails: 5 feet off, and 15 more.
        (11, "15", 1),
        (10, "60", 4),
        (10, "5", 2),
    ],
)
def test_push(save: int, feet: str, to: int) -> None:
    # Out of reach after a failure, so the two strikes left find nobody.
    world, hero, foe = flurrying("push", [save], feet=feet)
    take(world, hero, FLURRY, [12] if to > 1 else [12, 1, 1])
    assert foe.position == Cell(to, 0)


def test_addle_until_the_start_of_its_next_turn() -> None:
    world, hero, foe = flurrying("addle")
    watch = Watch(foe)
    foe.attach(watch)
    take(world, hero, FLURRY, [12, 1, 1])
    Retreat(hero, foe, world=world).execute(rng=ScriptedRng([]))
    # No save is rolled, and nobody may answer.
    assert watch.offers == 0
    hero.position = Cell(0, 0)
    begin(world, foe, 1)
    begin(world, hero, 2)
    Retreat(hero, foe, world=world).execute(rng=ScriptedRng([]))
    assert watch.offers == 1


def test_it_addles_nobody_else() -> None:
    world, hero, foe = flurrying("addle")
    guard = one("Guard", cell=Cell(0, 1))
    world.seat(guard, "foes")
    watch = Watch(guard)
    guard.attach(watch)
    take(world, hero, FLURRY, [12, 1, 1], target="first of enemies")
    Retreat(hero, guard, world=world).execute(rng=ScriptedRng([]))
    assert watch.offers == 1


def test_no_other_strike_does_it(strike: Strike) -> None:
    world, hero, foe = flurrying()
    strike(hero, foe, [12], weapon=UNARMED_STRIKE)
    take(world, hero, BonusUnarmedStrike.ID, [12])
    # No save is rolled: 60 - 1 - 1.
    assert (foe.hp, foe.has_condition(PRONE)) == (58, False)


def test_nor_a_miss_or_a_target_that_is_prone() -> None:
    world, hero, foe = flurrying()
    # 11 + 3 = 14 misses.
    take(world, hero, FLURRY, [11, 11, 11])
    assert not foe.has_condition(PRONE)
    foe.effects.apply(Prone(foe))
    begin(world, hero, 2)
    take(world, hero, FLURRY, [1, 12, 1, 1, 1, 1])
    # 60 - 1, and no save.
    assert foe.hp == 59


def test_nor_one_the_policy_declines() -> None:
    world, hero, foe = fight(FlurryOfBlows, OpenHandTechnique, entries=[])
    take(world, hero, FLURRY, [12, 12])
    # 60 - 1 - 1.
    assert (foe.hp, foe.has_condition(PRONE)) == (58, False)


def test_the_profile() -> None:
    _, hero, _ = fight()
    # 8 + 2 + 3 = 13.
    assert OpenHandTechnique.DEBUFF_PROFILE.of(OpenHandTechnique(hero)) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
        save=Save(Ability.DEXTERITY, 13),
    )
