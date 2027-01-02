"""Extra Attack (XPHB 53): "You can attack twice instead of once whenever you take
the Attack action on your turn."

The hero has Strength 16 and level 5: a greatsword at +6 for 2d6 + 3 against AC 15,
so an 8 misses and a 9 hits.
"""

from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.attack import Attack
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.extra_attack import ExtraAttack
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory
from weapon_fixtures import GREATSWORD


def fight(*, has: bool = True) -> tuple[World, Creature, Creature]:
    hero = fighter("Hero", GREATSWORD, seat=HERO, strength=16)
    foe = fighter("Foe", cell=1)
    world = seated([hero], [foe])
    if has:
        hero.attach(ExtraAttack(hero))
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def test_one_attack_action_is_two_attacks(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight()
    # 4 + 5 + 3 = 12, then a Critical Hit's 4d6 of 2s + 3 = 11.
    Attack(hero, foe, world=world).execute(rng=scripted_rng([9, 4, 5]))
    assert not hero.economy.can_spend(ActionCost.ACTION)
    Attack(hero, foe, world=world).execute(rng=scripted_rng([20, 2, 2, 2, 2]))
    assert foe.hp == 60 - 12 - 11
    assert not Attack(hero, foe, world=world).is_legal()


def test_a_miss_is_one_of_them(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight()
    # 8 + 6 = 14 misses, and 1 + 1 + 3 = 5 is the second attack's.
    Attack(hero, foe, world=world).execute(rng=scripted_rng([8]))
    Attack(hero, foe, world=world).execute(rng=scripted_rng([9, 1, 1]))
    assert foe.hp == 60 - 5
    assert not Attack(hero, foe, world=world).is_legal()


def test_each_attack_action_is_two(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight()
    hero.economy.grant(ActionCost.ACTION)
    # Two actions, four attacks of 1 + 1 + 3 = 5.
    for _ in range(4):
        Attack(hero, foe, world=world).execute(rng=scripted_rng([9, 1, 1]))
    assert foe.hp == 60 - 20
    assert not Attack(hero, foe, world=world).is_legal()


def test_without_it_the_action_is_one_attack(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(has=False)
    # 1 + 1 + 3 = 5, once.
    Attack(hero, foe, world=world).execute(rng=scripted_rng([9, 1, 1]))
    assert foe.hp == 60 - 5
    assert not Attack(hero, foe, world=world).is_legal()


def test_the_profile_is_one_attack_more() -> None:
    _, hero, _ = fight()
    assert ExtraAttack.BUFF_PROFILE is not None
    assert ExtraAttack.BUFF_PROFILE.of(ExtraAttack(hero)) == Perturbation(
        extra_attacks=1
    )
