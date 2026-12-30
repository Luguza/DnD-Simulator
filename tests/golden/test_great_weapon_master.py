"""Great Weapon Master (XPHB 204): "Heavy Weapon Mastery. When you hit a creature
with a weapon that has the Heavy property as part of the Attack action on your turn,
you can cause the weapon to deal extra damage to the target. The extra damage equals
your Proficiency Bonus. Hew. Immediately after you score a Critical Hit with a Melee
weapon or reduce a creature to 0 Hit Points with one, you can make one attack with
the same weapon as a Bonus Action."

The hero has Strength 16 and level 5, a Proficiency Bonus of 3: a greatsword at +6
for 2d6 + 3 against AC 15, so an 8 misses and a 9 hits. The Attack action is two
attacks.
"""

from collections.abc import Sequence
from typing import Any

import pytest
from mastery_fixtures import HERO, at, fighter, seated

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.move import Move
from dndsim.actions.unarmed import ShoveDown
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.turn import offers, take_turn
from dndsim.engine.world import World
from dndsim.features.feats.great_weapon_master import GreatWeaponMaster
from dndsim.features.feats.hew import Hew
from dndsim.features.mastery.graze import Graze
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import WEAPON
from weapon_fixtures import GREATSWORD, HANDAXE, LONGBOW, LONGSWORD

GWM = GreatWeaponMaster.ID


class Idle:
    """A policy that ends the turn at once."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


def fight(
    weapon: Weapon = GREATSWORD, *, hp: int = 60, cells: tuple[int, int] = (1, -1)
) -> tuple[World, Creature, Creature, Creature]:
    """The hero with a foe at each of `cells`, its turn begun."""
    hero = fighter("Hero", weapon, seat=HERO, strength=16, dexterity=16)
    one = fighter("One", cell=cells[0], hp=hp)
    two = fighter("Two", cell=cells[1])
    world = seated([hero], [one, two])
    hero.attach(GreatWeaponMaster(hero))
    hero.economy.turn_started(hero.speed_ft)
    hero.economy.allow_attacks(2)
    return world, hero, one, two


def attack(world: World, hero: Creature, foe: Creature) -> Attack:
    return Attack(hero, foe, world=world)


def hews(world: World, hero: Creature) -> list[Hew]:
    return [offer for offer in offers(world, hero) if isinstance(offer, Hew)]


def test_a_heavy_weapon_deals_the_proficiency_bonus_more(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, _ = fight()
    # 4 + 5 + 3 = 12, and 3.
    result = attack(world, hero, one).execute(rng=scripted_rng([9, 4, 5]))
    assert result.damage_dealt == 15


def test_a_critical_hit_does_not_double_it(strike: Strike) -> None:
    _, hero, one, _ = fight()
    # 1 + 2 + 3 + 4 + 3 = 13, and 3.
    struck = strike(hero, one, [20, 1, 2, 3, 4], attack_action=True)
    assert struck.parts_by_source == {WEAPON: 13, GWM: 3}


def test_a_heavy_bow_has_it_too(strike: Strike) -> None:
    world, hero, one, _ = fight(LONGBOW, cells=(6, -6))
    # 5 + 3 = 8, and 3.
    struck = strike(hero, one, [9, 5], attack_action=True, world=world)
    assert struck.parts_by_source == {WEAPON: 8, GWM: 3}


def test_only_the_attack_action_on_its_own_turn_with_a_heavy_weapon(
    strike: Strike,
) -> None:
    world, hero, one, _ = fight()
    # 4 + 5 + 3 = 12 from an attack of no action, and again on the foes' turn.
    assert strike(hero, one, [9, 4, 5]).damage_dealt == 12
    at(world, 1, one.initiative)
    assert strike(hero, one, [9, 4, 5], attack_action=True).damage_dealt == 12
    # 5 + 3 = 8.
    _, hero, one, _ = fight(LONGSWORD)
    assert strike(hero, one, [9, 5], attack_action=True).damage_dealt == 8


def test_a_critical_hit_is_followed_by_a_bonus_action_attack(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, two = fight()
    assert hews(world, hero) == []
    attack(world, hero, one).execute(rng=scripted_rng([20, 1, 1, 1, 1]))
    offered = hews(world, hero)
    assert [(hew.target, hew.weapon) for hew in offered] == [
        (one, GREATSWORD),
        (two, GREATSWORD),
    ]
    # 4 + 5 + 3 = 12: a Bonus Action is no part of the Attack action.
    assert offered[1].execute(rng=scripted_rng([9, 4, 5])).damage_dealt == 12
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    # The Attack action has its second attack still.
    assert hero.economy.attacks == 1
    # Another Bonus Action would be for another Critical Hit.
    hero.economy.grant(ActionCost.BONUS_ACTION)
    assert hews(world, hero) == []


def test_a_kill_is_too_and_an_ordinary_hit_is_not(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # 1 + 1 + 3 + 3 = 8 leaves none of 8 hit points, and 1 of 9.
    world, hero, one, two = fight(hp=8)
    attack(world, hero, one).execute(rng=scripted_rng([9, 1, 1]))
    assert one.dead
    assert [hew.target for hew in hews(world, hero)] == [two]
    world, hero, one, _ = fight(hp=9)
    attack(world, hero, one).execute(rng=scripted_rng([9, 1, 1]))
    assert one.hp == 1
    assert hews(world, hero) == []


def test_a_kill_with_the_damage_of_a_miss_is(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, one, two = fight(hp=3)
    hero.attach(Graze(hero))
    # 8 + 6 = 14 misses, and Graze deals the Strength modifier, 3.
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    assert one.dead
    assert [hew.target for hew in hews(world, hero)] == [two]


def test_the_next_attack_of_the_action_is_too_late(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, _ = fight()
    attack(world, hero, one).execute(rng=scripted_rng([20, 1, 1, 1, 1]))
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    assert hews(world, hero) == []


def test_after_a_walk_or_another_action_it_is_too_late(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, two = fight(cells=(1, -3))
    # The last attack of the action, whose end closes nothing.
    hero.economy.attack()
    attack(world, hero, one).execute(rng=scripted_rng([20, 1, 1, 1, 1]))
    assert [hew.target for hew in hews(world, hero)] == [one]
    Move(hero, two, world=world).execute(rng=scripted_rng([]))
    assert hero.distance_to(two) == 5
    assert hews(world, hero) == []
    world, hero, one, _ = fight()
    attack(world, hero, one).execute(rng=scripted_rng([20, 1, 1, 1, 1]))
    hero.economy.grant(ActionCost.ACTION)
    Dash(hero).execute(rng=scripted_rng([]))
    assert hews(world, hero) == []


def test_it_does_not_last_into_the_next_turn(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, one, _ = fight()
    attack(world, hero, one).execute(rng=scripted_rng([20, 1, 1, 1, 1]))
    assert len(hews(world, hero)) == 2  # one for each foe
    take_turn(world, hero, 1, policy=Idle(), rng=scripted_rng([]))
    hero.economy.turn_started(hero.speed_ft)
    assert hews(world, hero) == []


@pytest.mark.parametrize(
    ("weapon", "cells", "damage"),
    [
        (LONGBOW, (6, -6), [1]),  # no Melee weapon
        (HANDAXE, (3, -3), [1]),  # thrown, and out of the hand
        (UNARMED_STRIKE, (1, -1), []),  # no weapon
    ],
)
def test_no_hew_without_a_melee_weapon_in_hand(
    strike: Strike, weapon: Weapon, cells: tuple[int, int], damage: list[int]
) -> None:
    world, hero, one, _ = fight(weapon, hp=1, cells=cells)
    strike(hero, one, [19, *damage], world=world)
    assert one.dead
    assert hews(world, hero) == []


def test_no_hew_after_a_shove_or_a_second_attack_action(
    scripted_rng: ScriptedRngFactory,
) -> None:
    for again in (False, True):
        world, hero, one, two = fight()
        if again:
            hero.economy.grant(ActionCost.ACTION)
            attack(world, hero, two).execute(rng=scripted_rng([8]))
        attack(world, hero, one).execute(rng=scripted_rng([20, 1, 1, 1, 1]))
        # The shove is the last attack of the action, or the first of another.
        ShoveDown(hero, two, world=world).execute(rng=scripted_rng([20]))
        assert hews(world, hero) == []


def test_no_hew_from_an_attack_on_another_s_turn(strike: Strike) -> None:
    world, hero, one, _ = fight()
    at(world, 1, one.initiative)
    strike(hero, one, [20, 1, 1, 1, 1])
    assert hews(world, hero) == []


def test_the_profile_is_the_proficiency_bonus_on_each_hit() -> None:
    _, hero, _, _ = fight()
    assert GreatWeaponMaster.BUFF_PROFILE is not None
    # Level 5 has 3.
    assert GreatWeaponMaster.BUFF_PROFILE.of(GreatWeaponMaster(hero)) == Perturbation(
        damage_per_hit=3
    )
