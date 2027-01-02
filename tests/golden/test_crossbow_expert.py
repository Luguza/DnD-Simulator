"""Crossbow Expert (XPHB 203): "Ignore Loading. You ignore the Loading property of the
Hand Crossbow, Heavy Crossbow, and Light Crossbow (all called crossbows elsewhere in
this feat). If you're holding one of them, you can load a piece of ammunition into it
even if you lack a free hand. Firing in Melee. Being within 5 feet of an enemy doesn't
impose Disadvantage on your attack rolls with crossbows. Dual Wielding. When you make
the extra attack of the Light property, you can add your ability modifier to the damage
of the extra attack if that attack is with a crossbow that has the Light property and
you aren't already adding that modifier to the damage."

The hero has Dexterity 16: a hand crossbow at +6 against AC 15, so an 8 misses and a 9
hits, for 1d6 + 3; a natural 20 is a Critical Hit. The foe stands 5 feet away.
"""

from types import MappingProxyType

import pytest
from mastery_fixtures import HERO, seated

from dndsim.actions.attack import Attack
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.world import World
from dndsim.features.feats.crossbow_expert import CrossbowExpert
from dndsim.features.feats.two_weapon_fighting import TwoWeaponFighting
from dndsim.rules.enums import Ability
from golden_harness import ScriptedRngFactory, Strike
from weapon_fixtures import (
    BLOWGUN,
    HAND_CROSSBOW,
    HEAVY_CROSSBOW,
    LONGBOW,
    SHORTSWORD,
)


def fight(
    *held: Weapon, dexterity: int = 16, away: int = 1, expert: bool = True
) -> tuple[World, Creature, Creature]:
    """The hero with `held` and 20 of each ammunition, its turn begun."""

    def creature(name: str, cell: int, dexterity: int, *arms: Weapon) -> Creature:
        scores = dict.fromkeys(Ability, 10) | {Ability.DEXTERITY: dexterity}
        weapon, off_hand = (*arms, None, None)[:2]
        return Creature(
            name=name,
            stats=StatBlock(abilities=MappingProxyType(scores), max_hp=60, level=5),
            position=Cell(cell, 0),
            weapon=weapon,
            off_hand=off_hand,
            ammunition={"Bolt": 20, "Needle": 20, "Arrow": 20},
            armour=Armour.natural(15),
            initiative=HERO,
        )

    hero, foe = creature("Hero", 0, dexterity, *held), creature("Foe", away, 10)
    world = seated([hero], [foe])
    if expert:
        hero.attach(CrossbowExpert(hero))
    hero.economy.allow_attacks(2)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


@pytest.mark.parametrize("crossbow", [HAND_CROSSBOW, HEAVY_CROSSBOW])
def test_a_crossbow_is_loaded_for_each_attack(
    scripted_rng: ScriptedRngFactory, crossbow: Weapon
) -> None:
    world, hero, foe = fight(crossbow, away=4)
    # Two attacks of one action: a miss at 8 + 6 = 14, then 9 + 6 = 15 for 4 + 3 = 7.
    shot = Attack(hero, foe, world=world)
    shot.execute(rng=scripted_rng([8]))
    assert shot.execute(rng=scripted_rng([9, 4])).damage_dealt == 7
    assert hero.ammunition("Bolt") == 18


@pytest.mark.parametrize(
    ("weapon", "expert"), [(HAND_CROSSBOW, False), (BLOWGUN, True)]
)
def test_loading_stands_without_the_feat_and_for_another_weapon(
    scripted_rng: ScriptedRngFactory, weapon: Weapon, expert: bool
) -> None:
    world, hero, foe = fight(weapon, away=4, expert=expert)
    shot = Attack(hero, foe, world=world)
    shot.execute(rng=scripted_rng([8]))
    assert not shot.is_legal()


def test_a_hand_crossbow_is_loaded_with_the_other_hand_full(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # Without the feat the shortsword is stowed for a hand to load with.
    both = (HAND_CROSSBOW, SHORTSWORD)
    for expert, held in ((True, both), (False, (HAND_CROSSBOW,))):
        world, hero, foe = fight(*both, away=4, expert=expert)
        Attack(hero, foe, world=world).execute(rng=scripted_rng([8]))
        assert hero.held == held


def test_no_disadvantage_within_5_feet_of_an_enemy(strike: Strike) -> None:
    world, hero, foe = fight(HAND_CROSSBOW)
    # One d20: 9 + 6 = 15 hits, for 4 + 3 = 7.
    assert strike(hero, foe, [9, 4], world=world).damage_dealt == 7
    # Two d20s without the feat: the lower, 8, misses.
    world, hero, foe = fight(HAND_CROSSBOW, expert=False)
    assert strike(hero, foe, [9, 8], world=world).damage_dealt == 0


def test_the_disadvantage_stands_for_a_bow_and_at_long_range(strike: Strike) -> None:
    # Two d20s each, and the lower, 8, misses: 0.
    world, hero, foe = fight(LONGBOW)
    assert strike(hero, foe, [9, 8], world=world).damage_dealt == 0
    # 35 feet, past the hand crossbow's 30.
    world, hero, foe = fight(HAND_CROSSBOW, away=7)
    assert strike(hero, foe, [9, 8], world=world).damage_dealt == 0


def test_the_extra_attack_takes_the_modifier(strike: Strike) -> None:
    world, hero, foe = fight(HAND_CROSSBOW)
    # 4 + 3 = 7, and on a Critical Hit 4 + 5 + 3 = 12.
    assert strike(hero, foe, [9, 4], world=world, light=True).damage_dealt == 7
    assert strike(hero, foe, [20, 4, 5], world=world, light=True).damage_dealt == 12


def test_the_modifier_is_added_once(strike: Strike) -> None:
    world, hero, foe = fight(HAND_CROSSBOW)
    hero.attach(TwoWeaponFighting(hero))
    # 4 + 3 = 7, with both feats or in an attack that has the modifier anyway.
    assert strike(hero, foe, [9, 4], world=world, light=True).damage_dealt == 7
    assert strike(hero, foe, [9, 4], world=world).damage_dealt == 7


def test_the_modifier_is_a_crossbow_s_and_a_positive_one(strike: Strike) -> None:
    # A shortsword's 1d6 alone, 4.
    world, hero, foe = fight(SHORTSWORD)
    assert strike(hero, foe, [9, 4], world=world, light=True).damage_dealt == 4
    # Dexterity 8: 13 + 3 - 1 = 15 hits, and -1 is added once: 4 - 1 = 3.
    world, hero, foe = fight(HAND_CROSSBOW, dexterity=8)
    assert strike(hero, foe, [13, 4], world=world, light=True).damage_dealt == 3
