"""Polearm Master (XPHB 206): "Pole Strike. Immediately after you take the Attack
action and attack with a Quarterstaff, a Spear, or a weapon that has the Heavy and
Reach properties, you can use a Bonus Action to make a melee attack with the opposite
end of the weapon. The weapon deals Bludgeoning damage, and the weapon's damage die
for this attack is a d4. Reactive Strike. While you're holding a Quarterstaff, a
Spear, or a weapon that has the Heavy and Reach properties, you can take a Reaction
to make one melee attack against a creature that enters the reach you have with that
weapon."

The hero has Strength 16 and level 5: a halberd, Heavy with a reach of 10 feet, at +6
for 1d10 + 3 against AC 15, so an 8 misses and a 9 hits. What the Reaction's attack
rolls is on the world's dice.
"""

from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import pytest
from mastery_fixtures import FOES, HERO, at, fighter, give, seated

from dndsim.actions.attack import Attack
from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.move import Move
from dndsim.actions.unarmed import ShoveDown
from dndsim.conditions.charmed import Charmed
from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import PREVENTED
from dndsim.engine.turn import offers, take_turn
from dndsim.engine.world import World
from dndsim.features.feats.pole_strike import PoleStrike
from dndsim.features.feats.polearm_master import PolearmMaster
from dndsim.features.mastery.cleave import Cleave
from dndsim.features.mastery.graze import Graze
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost, DamageType, Mastery
from golden_harness import ScriptedRngFactory
from interaction_fixtures import Immune, Resists
from weapon_fixtures import (
    GREATSWORD,
    HALBERD,
    LONGSWORD,
    QUARTERSTAFF,
    SPEAR,
)

GLAIVE = Weapon(
    name="Glaive",
    damage=HALBERD.damage,
    damage_type=DamageType.SLASHING,
    properties=HALBERD.properties,
    mastery=Mastery.GRAZE,
    reach_ft=10,
    martial=True,
)
TWO_HANDED_STAFF = replace(QUARTERSTAFF, damage=Dice(1, 8))


class Idle:
    """A policy that ends the turn at once."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


def fight(
    scripted_rng: ScriptedRngFactory,
    *follows: int,
    weapon: Weapon = HALBERD,
    other: Weapon | None = None,
    cells: tuple[int, ...] = (1, -1),
    declines: bool = False,
    cleaves: bool = False,
) -> tuple[World, Creature, list[Creature]]:
    """The hero with a foe at each of `cells`, its turn begun. One that `cleaves`
    has a policy for that alone."""
    hero = fighter("Hero", *filter(None, (weapon, other)), seat=HERO, strength=16)
    foes = [fighter(f"Foe {cell}", cell=cell) for cell in cells]
    world = seated([hero], foes, scripted_rng(follows))
    if cleaves:
        hero.attach(PolearmMaster(hero))
        give(hero, world, Cleave)
    else:
        give(hero, world, PolearmMaster, declines=declines)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foes


def attack(
    world: World, hero: Creature, foe: Creature, weapon: Weapon | None = None
) -> Attack:
    return Attack(hero, foe, weapon=weapon, world=world)


def strikes(world: World, hero: Creature) -> list[PoleStrike]:
    return [offer for offer in offers(world, hero) if isinstance(offer, PoleStrike)]


def test_the_bonus_action_deals_a_d4_of_bludgeoning(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, two) = fight(scripted_rng)
    # Half of Bludgeoning damage, and none of Slashing.
    two.attach(Resists(two, DamageType.BLUDGEONING))
    two.attach(Immune(two, DamageType.SLASHING))
    assert strikes(world, hero) == []
    # 8 + 3 = 11.
    result = attack(world, hero, one).execute(rng=scripted_rng([9, 8]))
    assert result.damage_dealt == 11
    offered = strikes(world, hero)
    assert [strike.target for strike in offered] == [one, two]
    # 4 + 3 = 7, halved to 3.
    assert offered[1].execute(rng=scripted_rng([9, 4])).damage_dealt == 3
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    hero.economy.grant(ActionCost.BONUS_ACTION)
    assert strikes(world, hero) == []


def test_a_critical_hit_doubles_the_d4_and_the_next_attack_is_the_weapon_s(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, _) = fight(scripted_rng)
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    # 3 + 4 + 3 = 10.
    pole = strikes(world, hero)[0]
    assert pole.execute(rng=scripted_rng([20, 3, 4])).damage_dealt == 10
    # 10 + 3 = 13.
    hero.economy.grant(ActionCost.ACTION)
    result = attack(world, hero, one).execute(rng=scripted_rng([9, 10]))
    assert result.damage_dealt == 13


def test_graze_deals_the_type_of_the_opposite_end(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, _) = fight(scripted_rng, weapon=GLAIVE)
    hero.attach(Graze(hero))
    one.attach(Immune(one, DamageType.BLUDGEONING))
    # 8 + 6 = 14 misses, for 3 Slashing, and for 3 Bludgeoning.
    assert attack(world, hero, one).execute(rng=scripted_rng([8])).damage_dealt == 3
    pole = strikes(world, hero)[0]
    assert pole.execute(rng=scripted_rng([8])).damage_dealt == 0


def test_cleave_from_it_is_the_weapon_s_own(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, (one, two) = fight(scripted_rng, 9, 10, cells=(1, 2), cleaves=True)
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    pole = strikes(world, hero)[0]
    # 4 + 3 = 7, and the d10 without the modifier for the second creature.
    assert pole.execute(rng=scripted_rng([9, 4])).damage_dealt == 7
    assert two.hp == 60 - 10


@pytest.mark.parametrize(
    ("weapon", "offered"),
    [
        (QUARTERSTAFF, True),
        (TWO_HANDED_STAFF, True),
        (SPEAR, True),
        (GREATSWORD, False),  # Heavy without Reach
        (LONGSWORD, False),
    ],
)
def test_the_weapons_it_takes(
    scripted_rng: ScriptedRngFactory, weapon: Weapon, offered: bool
) -> None:
    world, hero, (one, _) = fight(scripted_rng, weapon=weapon)
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    assert bool(strikes(world, hero)) is offered


def test_it_waits_for_the_last_attack_of_the_action(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, _) = fight(scripted_rng, weapon=SPEAR, other=LONGSWORD)
    hero.economy.allow_attacks(2)
    attack(world, hero, one, SPEAR).execute(rng=scripted_rng([8]))
    assert strikes(world, hero) == []
    # The longsword's is the last, and the spear's was one of them.
    attack(world, hero, one, LONGSWORD).execute(rng=scripted_rng([8]))
    assert {strike.weapon for strike in strikes(world, hero)} == {SPEAR}


def test_a_spear_thrown_or_a_foe_out_of_reach_is_no_melee_attack(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (near, far) = fight(scripted_rng, weapon=SPEAR, cells=(1, 4))
    attack(world, hero, near).execute(rng=scripted_rng([8]))
    assert [strike.target for strike in strikes(world, hero)] == [near]
    world, hero, (far, _) = fight(scripted_rng, weapon=SPEAR, cells=(4, 5))
    attack(world, hero, far).execute(rng=scripted_rng([8]))
    assert strikes(world, hero) == []


def test_after_a_walk_another_action_or_the_turn_it_is_too_late(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, two) = fight(scripted_rng, cells=(1, -4))
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    Move(hero, two, world=world).execute(rng=scripted_rng([]))
    assert strikes(world, hero) == []
    world, hero, (one, _) = fight(scripted_rng)
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    hero.economy.grant(ActionCost.ACTION)
    Dash(hero).execute(rng=scripted_rng([]))
    assert strikes(world, hero) == []
    world, hero, (one, _) = fight(scripted_rng)
    hero.economy.allow_attacks(2)
    for _ in range(2):
        attack(world, hero, one).execute(rng=scripted_rng([8]))
    hero.economy.grant(ActionCost.ACTION)
    # The first attack of a second Attack action.
    ShoveDown(hero, one, world=world).execute(rng=scripted_rng([20]))
    assert strikes(world, hero) == []
    world, hero, (one, _) = fight(scripted_rng)
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    take_turn(world, hero, 1, policy=Idle(), rng=scripted_rng([]))
    hero.economy.turn_started(hero.speed_ft)
    assert strikes(world, hero) == []


def test_a_prevented_strike_leaves_the_weapon_as_it_is(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, two) = fight(scripted_rng)
    attack(world, hero, one).execute(rng=scripted_rng([8]))
    hero.effects.apply(Charmed(hero, caster=one))
    pole = strikes(world, hero)[0]
    assert pole.execute(rng=scripted_rng([])) is PREVENTED
    # 10 + 3 = 13.
    hero.economy.grant(ActionCost.ACTION)
    result = attack(world, hero, two).execute(rng=scripted_rng([9, 10]))
    assert result.damage_dealt == 13


def approach(world: World, foe: Creature, hero: Creature) -> None:
    """`foe` walks up to `hero` on its own turn."""
    at(world, 1, FOES)
    foe.economy.turn_started(foe.speed_ft)
    Move(foe, hero, world=world).execute(rng=world.aftermath.generator())


def test_a_creature_that_enters_the_reach_is_attacked(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, (one, two) = fight(scripted_rng, 9, 8, cells=(4, -4))
    approach(world, one, hero)
    # 8 + 3 = 11: the halberd's own damage, once on the way from 20 feet to 5.
    assert one.hp == 60 - 11
    assert hero.distance_to(one) == 5
    # The Reaction is spent.
    assert not hero.economy.can_spend(ActionCost.REACTION)
    approach(world, two, hero)
    assert two.hp == 60


def test_the_reach_is_the_weapon_s(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, (one,) = fight(scripted_rng, 9, 4, weapon=QUARTERSTAFF, cells=(2,))
    approach(world, one, hero)
    # 4 + 3 = 7, on the step from 10 feet to 5.
    assert one.hp == 60 - 7


def test_no_reaction_within_reach_for_an_ally_unasked_or_without_a_polearm(
    scripted_rng: ScriptedRngFactory,
) -> None:
    # From 10 feet to 5 is inside the halberd's reach already.
    world, hero, (one,) = fight(scripted_rng, cells=(2,))
    approach(world, one, hero)
    assert hero.economy.can_spend(ActionCost.REACTION)
    world, hero, _ = fight(scripted_rng, cells=(-6,))
    ally = fighter("Ally", cell=4)
    world.seat(ally, "heroes")
    approach(world, ally, hero)
    assert hero.economy.can_spend(ActionCost.REACTION)
    world, hero, (one,) = fight(scripted_rng, cells=(4,), declines=True)
    approach(world, one, hero)
    assert hero.economy.can_spend(ActionCost.REACTION)
    world, hero, (one,) = fight(scripted_rng, weapon=GREATSWORD, cells=(4,))
    approach(world, one, hero)
    assert hero.economy.can_spend(ActionCost.REACTION)


def test_the_profile_is_one_attack_more(scripted_rng: ScriptedRngFactory) -> None:
    _, hero, _ = fight(scripted_rng)
    assert PolearmMaster.BUFF_PROFILE is not None
    assert PolearmMaster.BUFF_PROFILE.of(PolearmMaster(hero)) == Perturbation(
        extra_attacks=1
    )
