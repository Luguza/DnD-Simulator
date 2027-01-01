"""Hill's Tumble (XPHB 192): "When you hit a Large or smaller creature with an attack
roll and deal damage to it, you can give that target the Prone condition", as often as
the Proficiency Bonus between Long Rests.

The Goliath is level 5 with Strength 16: a longsword at +6 for 1d8 + 3 against AC 15, so
an 8 misses and a 9 hits, and three uses.
"""

import pytest
from gate_fixtures import arm, hero_of
from mastery_fixtures import HERO, fighter, seated

from dndsim.apl.apl import Entry
from dndsim.conditions.prone import Prone
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.features.perturbation import Perturbation
from dndsim.features.species.goliath.giant_ancestry import GiantAncestry
from dndsim.features.species.goliath.hills_tumble import HillsTumble
from dndsim.rules.enums import Condition, DamageType, Size
from golden_harness import Strike
from interaction_fixtures import Immune
from weapon_fixtures import LONGSWORD


def fight(
    *, size: Size = Size.MEDIUM, declines: bool = False
) -> tuple[Creature, Creature]:
    hero = hero_of(5, strength=16, weapon=LONGSWORD)
    foe = fighter("Foe", cell=1, size=size)
    world = seated([hero], [foe])
    entries = [] if declines else [Entry(HillsTumble.ID)]
    arm(hero, world, entries, GiantAncestry, HillsTumble)
    return hero, foe


def uses(hero: Creature) -> int:
    return hero.resources[GiantAncestry.ID].current


@pytest.mark.parametrize("size", [Size.SMALL, Size.MEDIUM, Size.LARGE])
def test_a_hit_knocks_it_prone_with_no_save(strike: Strike, size: Size) -> None:
    hero, foe = fight(size=size)
    # 4 + 3 = 7, and no die more.
    assert strike(hero, foe, [9, 4]).damage_dealt == 7
    assert foe.has_condition(Condition.PRONE)
    assert uses(hero) == 2
    # The next attack has Advantage, the better of 2 and 9: 1 + 3 = 4. One that is
    # Prone already costs no second use.
    assert strike(hero, foe, [2, 9, 1]).damage_dealt == 4
    assert uses(hero) == 2


@pytest.mark.parametrize(
    "case", ["huge", "miss", "no damage", "declined", "no use", "prone"]
)
def test_nothing_otherwise(strike: Strike, case: str) -> None:
    size = Size.HUGE if case == "huge" else Size.MEDIUM
    hero, foe = fight(size=size, declines=case == "declined")
    if case == "no damage":
        foe.attach(Immune(foe, DamageType.SLASHING))
    if case == "no use":
        hero.resources.spend(GiantAncestry.ID, 3)
    if case == "prone":
        foe.effects.apply(Prone(foe))
    d20s = {"miss": [8], "prone": [9, 9, 4]}.get(case, [9, 4])
    strike(hero, foe, d20s)
    assert foe.has_condition(Condition.PRONE) is (case == "prone")
    # Each of the three that was left still is.
    assert uses(hero) == (0 if case == "no use" else 3)


def test_the_profile() -> None:
    hero, _ = fight()
    # No save, and until the Goliath's next turn for a target that stands up.
    assert HillsTumble.DEBUFF_PROFILE.of(HillsTumble(hero)) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
    )
