"""Extra Attack, the Monk's (XPHB 103): "You can attack twice instead of once whenever
you take the Attack action on your turn."

The Monk of `monk_fixtures.py` holds a Shortsword: +6 against AC 15, for 1d6 + 3.
"""

from dndsim.actions.attack import Attack
from dndsim.features.classes.monk.extra_attack import ExtraAttack
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory
from monk_fixtures import fight, monk
from weapon_fixtures import SHORTSWORD


def test_two_attacks_and_no_third(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(ExtraAttack, hero=monk(weapon=SHORTSWORD))
    for faces in ([9, 2], [20, 4, 5]):
        Attack(hero, foe, world=world).execute(rng=scripted_rng(faces))
        assert not hero.economy.can_spend(ActionCost.ACTION)
    # 2 + 3 = 5, and 4 + 5 + 3 = 12: 60 - 17.
    assert foe.hp == 43
    assert not Attack(hero, foe, world=world).is_legal()


def test_one_attack_without_it(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(hero=monk(weapon=SHORTSWORD))
    Attack(hero, foe, world=world).execute(rng=scripted_rng([9, 2]))
    assert not Attack(hero, foe, world=world).is_legal()


def test_the_profile() -> None:
    _, hero, _ = fight()
    # One attack more.
    assert ExtraAttack.BUFF_PROFILE.of(ExtraAttack(hero)) == Perturbation(
        extra_attacks=1
    )
