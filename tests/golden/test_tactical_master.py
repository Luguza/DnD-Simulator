"""Tactical Master (XPHB 92): "When you attack with a weapon whose mastery property you
can use, you can replace that property with the Push, Sap, or Slow property for that
attack." What the three do is XPHB 214: Push moves the creature hit "up to 10 feet
straight away", Sap gives it "Disadvantage on its next attack roll before the start of
your next turn", and Slow reduces "its Speed by 10 feet until the start of your next
turn" if the hit deals damage.

The hero is level 5 with Strength 16 and Dexterity 16: +6 to hit AC 15, so an 8 misses
and a 9 hits, for the weapon's dice + 3. The foe, 5 feet away, has a longsword (+3), a
Speed of 30 feet and 60 hit points.
"""

import pytest
from gate_fixtures import arm
from mastery_fixtures import HERO, fighter, seated

from dndsim.actions.attack import Attack, LightAttack
from dndsim.apl.apl import Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.engine.world import World
from dndsim.features.classes.fighter.tactical_master import TacticalMaster
from dndsim.features.mastery.graze import Graze
from dndsim.features.mastery.nick import Nick, NickAttack
from dndsim.features.mastery.push import PushMastery
from dndsim.features.mastery.sap import Sap
from dndsim.features.mastery.slow import Slow
from dndsim.rules.enums import Outcome
from golden_harness import ScriptedRngFactory, Strike
from weapon_fixtures import DAGGER, GREATSWORD, LONGSWORD, SHORTSWORD


def fight(
    chosen: str | None, *held: Weapon, masters: bool = True
) -> tuple[World, Creature, Creature]:
    """The hero's turn, `held` in its hands; its policy replaces with `chosen`."""
    hero = fighter("Hero", *held, seat=HERO, strength=16, dexterity=16, masters=masters)
    foe = fighter("Foe", LONGSWORD, cell=1)
    world = seated([hero], [foe], ScriptedRng([]))
    entries = [Entry(PushMastery.ID)]
    if chosen is not None:
        entries.append(Entry(TacticalMaster.ID, with_=(("mastery", chosen),)))
    features = (TacticalMaster, PushMastery, Sap, Slow, Graze, Nick)
    arm(hero, world, entries, *features)
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe


def state(hero: Creature, foe: Creature) -> tuple[int, int, bool]:
    """How far the foe is, its Speed, and whether it is sapped."""
    sapped = any(effect.name == "mastery.sapped" for effect in foe.effects)
    return hero.distance_to(foe), foe.speed_ft, sapped


@pytest.mark.parametrize(
    ("chosen", "after"),
    [
        ("push", (15, 30, False)),
        ("sap", (5, 30, True)),
        ("slow", (5, 20, False)),
        (None, (5, 30, False)),
    ],
)
def test_each_property_in_the_place_of_graze(
    strike: Strike, chosen: str | None, after: tuple[int, int, bool]
) -> None:
    _, hero, foe = fight(chosen, GREATSWORD)
    # 4 + 5 + 3 = 12, and 5 + 10 = 15 feet, or 30 - 10 = 20 feet of Speed; a
    # greatsword's own Graze leaves nothing on a hit.
    assert strike(hero, foe, [9, 4, 5]).damage_dealt == 12
    assert state(hero, foe) == after


def test_sap_gives_the_foe_s_next_attack_disadvantage(strike: Strike) -> None:
    _, hero, foe = fight("sap", GREATSWORD)
    strike(hero, foe, [9, 4, 5])
    # The lower of 19 and 2: 2 + 3 = 5 misses. The next has one d20: 12 + 3 = 15
    # hits, for 6.
    assert strike(foe, hero, [19, 2]).outcome is Outcome.MISS
    assert strike(foe, hero, [12, 6]).damage_dealt == 6


@pytest.mark.parametrize(("chosen", "dealt"), [("slow", 0), (None, 3)])
def test_the_property_replaced_does_nothing(
    strike: Strike, chosen: str | None, dealt: int
) -> None:
    _, hero, foe = fight(chosen, GREATSWORD)
    # 8 + 6 = 14 misses: Graze's 3, unless it is replaced; and Slow asks for a hit.
    assert strike(hero, foe, [8]).damage_dealt == dealt
    assert foe.speed_ft == 30


def test_for_that_attack_alone(strike: Strike) -> None:
    _, hero, foe = fight("push", LONGSWORD)
    # Pushed to 15 feet and not sapped by the longsword's own Sap: 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert state(hero, foe) == (15, 30, False)
    # The next attack, which replaces nothing, saps.
    _, hero, foe = fight(None, LONGSWORD)
    strike(hero, foe, [9, 5])
    assert state(hero, foe) == (5, 30, True)


def test_the_property_it_has_is_not_replaced_by_itself(strike: Strike) -> None:
    _, hero, foe = fight("sap", LONGSWORD)
    # The longsword's own Sap, once.
    strike(hero, foe, [9, 5])
    assert state(hero, foe) == (5, 30, True)


def test_not_with_a_weapon_whose_property_it_cannot_use(strike: Strike) -> None:
    _, hero, foe = fight("push", GREATSWORD, masters=False)
    # 12 damage, and nothing else.
    assert strike(hero, foe, [9, 4, 5]).damage_dealt == 12
    assert state(hero, foe) == (5, 30, False)


def test_not_with_an_unarmed_strike(strike: Strike) -> None:
    _, hero, foe = fight("push", GREATSWORD)
    # 1 + 3 = 4, of no mastery property.
    assert strike(hero, foe, [9], weapon=UNARMED_STRIKE).damage_dealt == 4
    assert state(hero, foe) == (5, 30, False)


def test_a_nick_in_use_is_not_replaced(scripted_rng: ScriptedRngFactory) -> None:
    world, hero, foe = fight("slow", SHORTSWORD, DAGGER)
    Attack(hero, foe, weapon=SHORTSWORD, world=world).execute(rng=scripted_rng([8]))
    # The dagger's extra attack is part of the Attack action by its Nick, which it
    # keeps: 4 damage, and a Speed of 30 still.
    nick = NickAttack(hero, foe, weapon=DAGGER, world=world)
    assert nick.execute(rng=scripted_rng([9, 4])).damage_dealt == 4
    assert foe.speed_ft == 30


def test_the_same_extra_attack_as_a_bonus_action(
    scripted_rng: ScriptedRngFactory,
) -> None:
    world, hero, foe = fight("slow", SHORTSWORD, DAGGER)
    Attack(hero, foe, weapon=SHORTSWORD, world=world).execute(rng=scripted_rng([8]))
    # It has no use for Nick, and slows: 30 - 10 = 20.
    light = LightAttack(hero, foe, weapon=DAGGER, world=world)
    assert light.execute(rng=scripted_rng([9, 4])).damage_dealt == 4
    assert foe.speed_ft == 20
