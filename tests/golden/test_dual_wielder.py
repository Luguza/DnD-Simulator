"""Dual Wielder (XPHB 203): "Enhanced Dual Wielding. When you take the Attack action on
your turn and attack with a weapon that has the Light property, you can make one extra
attack as a Bonus Action later on the same turn with a different weapon, which must be a
Melee weapon that lacks the Two-Handed property. You don't add your ability modifier to
the extra attack's damage unless that modifier is negative. Quick Draw. You can draw or
stow two weapons that lack the Two-Handed property when you would normally be able to
draw or stow only one."

The hero has Strength 16 and Dexterity 16: each weapon at +6 against AC 15, so an 8
misses and a 9 hits. The foe stands 5 feet away.
"""

from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.attack import Attack, LightAttack
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.feats.dual_wielder import DualWielder, DualWieldingAttack
from dndsim.features.feats.two_weapon_fighting import TwoWeaponFighting
from dndsim.features.mastery.nick import Nick, NickAttack
from dndsim.rules.enums import ActionCost
from golden_harness import ScriptedRngFactory
from weapon_fixtures import (
    DAGGER,
    GREATCLUB,
    HAND_CROSSBOW,
    LONGSWORD,
    RAPIER,
    SHORTSWORD,
)


def fight(
    *held: Weapon,
    carried: tuple[Weapon, ...] = (),
    strength: int = 16,
    dexterity: int = 16,
    feat: bool = True,
) -> tuple[World, Creature, Creature]:
    """The hero, its turn begun."""
    hero = fighter("Hero", *held, seat=HERO, strength=strength, dexterity=dexterity)
    for weapon in carried:
        hero.stowed[weapon] = 1  # type: ignore[index]
    foe = fighter("Foe", cell=1)
    world = seated([hero], [foe])
    if feat:
        hero.attach(DualWielder(hero))
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def extra(world: World, hero: Creature) -> dict[Weapon | None, DualWieldingAttack]:
    """The extra attacks offered, by weapon."""
    found = [each for each in offers(world, hero) if type(each) is DualWieldingAttack]
    return {each.weapon: each for each in found}


def attack(world: World, hero: Creature, foe: Creature, weapon: Weapon) -> Attack:
    return Attack(hero, foe, weapon=weapon, world=world)


def test_a_bonus_action_attack_with_a_weapon_that_is_not_light(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(SHORTSWORD, RAPIER)
    assert extra(world, hero) == {}
    # 4 + 3 = 7.
    attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([9, 4]))
    offered = extra(world, hero)
    assert list(offered) == [RAPIER]
    # 1d8 without the modifier: 5.
    assert offered[RAPIER].execute(rng=scripted_rng([9, 5])).damage_dealt == 5
    assert foe.hp == 60 - 7 - 5
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert extra(world, hero) == {}


def test_a_critical_hit_doubles_the_die(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(SHORTSWORD, RAPIER)
    attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([8]))
    # 2d8: 5 + 6 = 11.
    critical = extra(world, hero)[RAPIER].execute(rng=scripted_rng([20, 5, 6]))
    assert critical.damage_dealt == 11


def test_only_a_negative_modifier_is_added(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight(SHORTSWORD, RAPIER, strength=8, dexterity=8)
    attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([2]))
    # 13 + 3 - 1 = 15 hits; 5 - 1 = 4.
    struck = extra(world, hero)[RAPIER].execute(rng=scripted_rng([13, 5]))
    assert struck.damage_dealt == 4


def test_two_weapon_fighting_adds_the_modifier(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(SHORTSWORD, RAPIER)
    hero.attach(TwoWeaponFighting(hero))
    attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([8]))
    # 5 + 3 = 8.
    struck = extra(world, hero)[RAPIER].execute(rng=scripted_rng([9, 5]))
    assert struck.damage_dealt == 8


def test_not_after_an_attack_with_a_weapon_that_is_not_light(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(SHORTSWORD, RAPIER)
    attack(world, hero, foe, RAPIER).execute(rng=scripted_rng([8]))
    assert extra(world, hero) == {}


def test_neither_a_ranged_nor_a_two_handed_weapon_nor_the_same_one(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(SHORTSWORD, carried=(GREATCLUB, HAND_CROSSBOW, DAGGER))
    attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([8]))
    assert list(extra(world, hero)) == [DAGGER]


def test_it_is_made_beside_the_light_property_s_own_extra_attack(
    scripted_rng: ScriptedRngFactory,
) -> None:
    for nick_first in (True, False):
        world, hero, foe = fight(SHORTSWORD, DAGGER)
        hero.attach(Nick(hero))
        # 4 + 3 = 7, then 1d4 and 1d4 without the modifier: 3 and 2, 12 in all.
        attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([9, 4]))
        nick = NickAttack(hero, foe, weapon=DAGGER, world=world)
        for each in (
            [nick, extra(world, hero)[DAGGER]]
            if nick_first
            else [extra(world, hero)[DAGGER], nick]
        ):
            each.execute(rng=scripted_rng([9, 3 if each is nick else 2]))
        assert foe.hp == 60 - 12
        assert not nick.is_legal()


def test_the_first_weapon_stays_the_first_when_it_is_stowed(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(RAPIER, DAGGER, carried=(LONGSWORD,))
    hero.attach(Nick(hero))
    attack(world, hero, foe, DAGGER).execute(rng=scripted_rng([8]))
    # The longsword takes the dagger's hand: 1d8, 5.
    struck = extra(world, hero)[LONGSWORD].execute(rng=scripted_rng([9, 5]))
    assert struck.damage_dealt == 5
    assert hero.held == (RAPIER, LONGSWORD)
    assert not NickAttack(hero, foe, weapon=DAGGER, world=world).is_legal()


def test_the_first_weapon_stays_the_first_when_nick_s_attack_stows_it(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight(SHORTSWORD, DAGGER)
    hero.attach(Nick(hero))
    hero.stow(1)
    hero.shield = True
    attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([8]))
    nick = NickAttack(hero, foe, weapon=DAGGER, world=world)
    nick.execute(rng=scripted_rng([8]))
    assert hero.held == (DAGGER,)
    # A swap is left to draw it, and it is still no different weapon.
    hero.economy.grant_swap()
    hero.economy.grant_swap()
    assert SHORTSWORD in hero.stowed
    assert list(extra(world, hero)) == [DAGGER]


def test_quick_draw_draws_a_second_weapon(scripted_rng: ScriptedRngFactory) -> None:
    for feat in (True, False):
        world, hero, foe = fight(carried=(SHORTSWORD, DAGGER), feat=feat)
        # The attack draws the shortsword, which is the one weapon it would let the
        # hero draw; the dagger is a second.
        attack(world, hero, foe, SHORTSWORD).execute(rng=scripted_rng([8]))
        second = LightAttack(hero, foe, weapon=DAGGER, world=world)
        assert second.is_legal() is feat
