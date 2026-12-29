"""Topple (XPHB 214): "If you hit a creature with this weapon, you can force the
creature to make a Constitution saving throw (DC 8 plus the ability modifier used to
make the attack roll and your Proficiency Bonus). On a failed save, the creature has
the Prone condition."

The hero has Strength 16: a maul at +6 for 2d6 + 3 against AC 15, and a DC of
8 + 3 + 3 = 14. The foe saves at +0, on the world's dice.
"""

import pytest
from mastery_fixtures import HERO, fighter, give, seated

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.features.mastery.topple import Topple
from dndsim.features.perturbation import Perturbation, Save
from dndsim.rules.enums import Ability, Condition, Size
from golden_harness import ScriptedRngFactory, Strike
from weapon_fixtures import MAUL


def pair(
    scripted_rng: ScriptedRngFactory,
    *saves: int,
    masters: bool = True,
    declines: bool = False,
    size: Size = Size.MEDIUM,
    hp: int = 60,
) -> tuple[Creature, Creature]:
    hero = fighter("Hero", MAUL, seat=HERO, strength=16, masters=masters)
    foe = fighter("Foe", cell=1, size=size, hp=hp)
    world = seated([hero], [foe], scripted_rng(saves))
    give(hero, world, Topple, declines=declines)
    return hero, foe


@pytest.mark.parametrize(("d20", "falls"), [(13, True), (14, False)])
@pytest.mark.parametrize("size", [Size.MEDIUM, Size.HUGE])
def test_a_hit_is_a_constitution_save_against_14(
    strike: Strike, scripted_rng: ScriptedRngFactory, d20: int, falls: bool, size: Size
) -> None:
    hero, foe = pair(scripted_rng, d20, size=size)
    # 3 + 4 + 3 = 10.
    assert strike(hero, foe, [9, 3, 4]).damage_dealt == 10
    assert foe.has_condition(Condition.PRONE) is falls


def test_no_save_on_a_miss_unmastered_or_not_wanted(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    # 8 + 6 = 14 misses; no save is scripted, and one rolled would fail the test.
    hero, foe = pair(scripted_rng)
    strike(hero, foe, [8])
    assert not foe.has_condition(Condition.PRONE)
    for hero, foe in (
        pair(scripted_rng, masters=False),
        pair(scripted_rng, declines=True),
    ):
        strike(hero, foe, [9, 3, 4])
        assert not foe.has_condition(Condition.PRONE)


def test_a_creature_the_hit_kills_does_not_save(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    # 3 + 4 + 3 = 10, all it has.
    hero, foe = pair(scripted_rng, hp=10)
    strike(hero, foe, [9, 3, 4])
    assert foe.dead


def test_the_profile() -> None:
    assert Topple.DEBUFF_PROFILE is not None
    topple = Topple(fighter("Hero", MAUL, seat=HERO, strength=16))
    # 8 + 3 + 3 = 14.
    assert Topple.DEBUFF_PROFILE.of(topple) == Perturbation(
        advantage_against=True,
        targets="target",
        duration=Duration.until_start_of_next_turn_of(HERO),
        save=Save(Ability.CONSTITUTION, 14),
    )
