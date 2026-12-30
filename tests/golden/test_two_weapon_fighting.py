"""Two-Weapon Fighting (XPHB 210): "When you make an extra attack as a result of using
a weapon that has the Light property, you can add your ability modifier to the damage
of that attack if you aren't already adding it to the damage."

Light (XPHB 213) leaves the modifier out of the extra attack's damage "unless that
modifier is negative". The hero has a shortsword and a dagger, and Dexterity 16 where
a case names none: +6 against AC 15, so a 9 hits, for 1d6 or 1d4.
"""

import pytest
from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.attack import Attack, LightAttack
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.feats.two_weapon_fighting import TwoWeaponFighting
from dndsim.features.mastery.nick import Nick, NickAttack
from golden_harness import ScriptedRngFactory
from weapon_fixtures import DAGGER, SHORTSWORD


def fight(
    dexterity: int = 16, strength: int = 10, *, feat: bool = True
) -> tuple[World, Creature, Creature]:
    """The hero's turn begun."""
    hero = fighter(
        "Hero", SHORTSWORD, DAGGER, seat=HERO, dexterity=dexterity, strength=strength
    )
    foe = fighter("Foe", cell=1)
    if feat:
        hero.attach(TwoWeaponFighting(hero))
    world = seated([hero], [foe])
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


@pytest.mark.parametrize(
    ("feat", "faces", "dealt"),
    [
        (True, [9, 2], 5),  # 2 + 3
        (True, [20, 2, 4], 9),  # 2d4, 2 + 4, + 3 once
        (False, [9, 2], 2),  # the die alone
    ],
)
def test_the_extra_attack_adds_the_modifier(
    scripted_rng: ScriptedRngFactory, feat: bool, faces: list[int], dealt: int
) -> None:
    world, hero, foe = fight(feat=feat)
    first = Attack(hero, foe, weapon=SHORTSWORD, world=world)
    # 4 + 3 = 7, the modifier once: this one is no extra attack.
    assert first.execute(rng=scripted_rng([9, 4])).damage_dealt == 7
    extra = LightAttack(hero, foe, weapon=DAGGER, world=world)
    assert extra.execute(rng=scripted_rng(faces)).damage_dealt == dealt


def test_the_extra_attack_of_nick_too(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight()
    hero.attach(Nick(hero))
    Attack(hero, foe, weapon=SHORTSWORD, world=world).execute(rng=scripted_rng([8]))
    (nick,) = (one for one in offers(world, hero) if isinstance(one, NickAttack))
    # 2 + 3 = 5.
    assert nick.execute(rng=scripted_rng([9, 2])).damage_dealt == 5


@pytest.mark.parametrize(
    ("dexterity", "strength", "d20", "dealt"),
    [
        (8, 8, 13, 2),  # 13 + 3 - 1 = 15 hits: 3 - 1, already there, and once
        (10, 10, 12, 3),  # 12 + 3 = 15 hits: 3 + 0
        (10, 18, 8, 7),  # Finesse with Strength, 8 + 7 = 15 hits: 3 + 4
    ],
)
def test_the_modifier_is_the_attack_s_own_and_added_once(
    scripted_rng: ScriptedRngFactory,
    dexterity: int,
    strength: int,
    d20: int,
    dealt: int,
) -> None:
    world, hero, foe = fight(dexterity, strength)
    Attack(hero, foe, weapon=SHORTSWORD, world=world).execute(rng=scripted_rng([2]))
    extra = LightAttack(hero, foe, weapon=DAGGER, world=world)
    assert extra.execute(rng=scripted_rng([d20, 3])).damage_dealt == dealt
