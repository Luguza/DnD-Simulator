"""The Fighter's Extra Attack and Two Extra Attacks (XPHB 92): "You can attack twice
instead of once whenever you take the Attack action on your turn", and "You can attack
three times instead of once whenever you take the Attack action on your turn."

The hero has Strength 16 and level 5: a greatsword at +6 for 2d6 + 3 against AC 15.
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.attack import Attack
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.extra_attack import ExtraAttack
from dndsim.features.classes.fighter.two_extra_attacks import TwoExtraAttacks
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory
from weapon_fixtures import GREATSWORD


def fight(*features: type[Feature]) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", GREATSWORD, seat=HERO, strength=16)
    foe = fighter("Foe", cell=1)
    world = seated([hero], [foe])
    for feature in features:
        hero.attach(feature(hero))
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


@pytest.mark.parametrize(
    ("features", "attacks", "left"),
    [
        ((), 1, 55),
        ((ExtraAttack,), 2, 50),
        ((TwoExtraAttacks,), 3, 45),
        ((ExtraAttack, TwoExtraAttacks), 3, 45),
        ((TwoExtraAttacks, ExtraAttack), 3, 45),
    ],
)
def test_the_attacks_of_one_attack_action(
    scripted_rng: ScriptedRngFactory,
    features: tuple[type[Feature], ...],
    attacks: int,
    left: int,
) -> None:
    world, hero, foe = fight(*features)
    # 9 + 6 = 15 hits for 1 + 1 + 3 = 5: once, twice or three times off 60, and the
    # two features are no fourth attack.
    for _ in range(attacks):
        Attack(hero, foe, world=world).execute(rng=scripted_rng([9, 1, 1]))
        assert not hero.economy.can_spend(ActionCost.ACTION)
    assert foe.hp == left
    assert not Attack(hero, foe, world=world).is_legal()


def test_a_critical_hit_and_a_miss_among_three(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(ExtraAttack, TwoExtraAttacks)
    # 8 + 6 = 14 misses; 4 + 5 + 3 = 12; and 2 + 2 + 2 + 2 + 3 = 11: 60 - 23.
    for faces in ([8], [9, 4, 5], [20, 2, 2, 2, 2]):
        Attack(hero, foe, world=world).execute(rng=scripted_rng(faces))
    assert foe.hp == 37
    assert not Attack(hero, foe, world=world).is_legal()


@pytest.mark.parametrize("feature", [ExtraAttack, TwoExtraAttacks])
def test_each_profile_is_one_attack_more(feature: type[Feature]) -> None:
    # A second attack, and a third beside it.
    _, hero, _ = fight()
    assert feature.BUFF_PROFILE is not None
    assert feature.BUFF_PROFILE.of(feature(hero)) == Perturbation(extra_attacks=1)
