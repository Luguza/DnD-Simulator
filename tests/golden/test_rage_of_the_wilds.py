"""Rage of the Wilds (XPHB 55): "Whenever you activate your Rage, you gain one of the
following options of your choice. Bear. While your Rage is active, you have
Resistance to every damage type except Force, Necrotic, Psychic, and Radiant. Eagle.
When you activate your Rage, you can take the Disengage and Dash actions as part of
that Bonus Action. While your Rage is active, you can take a Bonus Action to take
both of those actions. Wolf. While your Rage is active, your allies have Advantage on
attack rolls against any enemy of yours within 5 feet of you."

The Barbarian is level 3 with Strength 16 and a Speed of 30 feet, at the west end of
a line; a foe with AC 15 stands 5 feet from it and an ally 10. The ally and the foe
are level 5 with Strength 16 and a longsword: +3 and +3, so an 8 misses and a 9 hits,
for 1d8 + 3. Two d20s in a script are a roll with Advantage, the higher counting.
"""

import pytest

from dndsim.actions.disengage import disengaged
from dndsim.apl.apl import Apl, Entry
from dndsim.apl.expr import AplLoadError
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.engine.turn import offers
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.wild_heart.rage_of_the_wilds import (
    RageOfTheWilds,
)
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.rules.enums import ActionCost, DamageType, Outcome
from golden_harness import Strike
from interaction_fixtures import TABLES, creature
from weapon_fixtures import GREATSWORD, LONGSWORD

ACTIONS = (Rage.ID, RageOfTheWilds.ID)
PARAMS = dict.fromkeys(ACTIONS, RageOfTheWilds.PARAMS)


def fight() -> tuple[World, Creature, Creature, Creature]:
    """The Barbarian, on its turn, its foe and its ally."""
    hero = creature("Hero", strength=16, level=3, ac=None, hp=200, weapon=GREATSWORD)
    foe = creature("Foe", cell=1, strength=16, weapon=LONGSWORD)
    ally = creature("Ally", cell=2, strength=16, weapon=LONGSWORD)
    world = World()
    world.seat(hero, "heroes")
    world.seat(foe, "foes")
    world.seat(ally, "heroes")
    for feature in (Rage, RageOfTheWilds):
        hero.attach(feature(hero, tables=TABLES))
    hero.economy.turn_started(hero.speed_ft)
    return world, hero, foe, ally


def take(world: World, hero: Creature, action: str, animal: str) -> bool:
    """Have the policy take `action`, and return whether it could."""
    policy = Apl(
        [Entry(action, with_=(("animal", animal),), move="hold")],
        actions=ACTIONS,
        params=PARAMS,
    ).bind(hero, world)
    command = policy.choose(hero, offers(world, hero))
    if command is None:
        return False
    assert action == command.ID
    command.execute(rng=ScriptedRng([]))
    return True


def end_rage(hero: Creature) -> None:
    """ "it ends early if you ... have the Incapacitated condition"."""
    gone = Incapacitated(hero)
    hero.effects.apply(gone)
    hero.effects.remove(gone)


def test_the_bear_resists_nine_types_and_not_the_four() -> None:
    world, hero, _, _ = fight()
    assert take(world, hero, Rage.ID, "bear")
    taken = {
        each.value: resolve_damage(hero, {each: 9}, rng=ScriptedRng([]))
        for each in DamageType
    }
    # Half of 9, rounded down, is 4; Force, Necrotic, Psychic and Radiant stay 9.
    assert taken == {
        "acid": 4,
        "bludgeoning": 4,
        "cold": 4,
        "fire": 4,
        "force": 9,
        "lightning": 4,
        "necrotic": 9,
        "piercing": 4,
        "poison": 4,
        "psychic": 9,
        "radiant": 9,
        "slashing": 4,
        "thunder": 4,
    }


def test_the_bear_is_gone_with_the_rage_and_another_may_follow() -> None:
    world, hero, _, _ = fight()
    take(world, hero, Rage.ID, "bear")
    end_rage(hero)
    # No Rage, no Resistance: all 9 Fire.
    assert resolve_damage(hero, {DamageType.FIRE: 9}, rng=ScriptedRng([])) == 9
    hero.economy.turn_started(hero.speed_ft)
    assert take(world, hero, Rage.ID, "wolf")
    # A new Rage with the Wolf: still all 9 Fire, and half of 9 Slashing, 4.
    assert resolve_damage(hero, {DamageType.FIRE: 9}, rng=ScriptedRng([])) == 9
    assert resolve_damage(hero, {DamageType.SLASHING: 9}, rng=ScriptedRng([])) == 4


@pytest.mark.parametrize(("animal", "feet"), [("eagle", 60), ("bear", 30)])
def test_the_eagle_dashes_and_disengages_as_the_rage_is_entered(
    animal: str, feet: int
) -> None:
    world, hero, _, _ = fight()
    take(world, hero, Rage.ID, animal)
    # 30 feet, and the Dash's 30 for the Eagle; the Rage's Bonus Action pays for all.
    assert hero.economy.movement_ft == feet
    assert disengaged(hero) is (animal == "eagle")
    assert hero.economy.actions == 1
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)


def test_the_eagle_s_bonus_action_takes_both_while_the_rage_lasts() -> None:
    world, hero, _, _ = fight()
    take(world, hero, Rage.ID, "eagle")
    # The Rage took this turn's Bonus Action.
    assert not take(world, hero, RageOfTheWilds.ID, "eagle")
    hero.economy.turn_started(hero.speed_ft)
    assert take(world, hero, RageOfTheWilds.ID, "eagle")
    # 30 + 30 feet on the new turn, for its Bonus Action and no use of Rage: 3
    # Rages at level 3, less the one entered.
    assert hero.economy.movement_ft == 60
    assert disengaged(hero)
    assert not hero.economy.can_spend(ActionCost.BONUS_ACTION)
    assert hero.resources[Rage.ID].current == 2
    end_rage(hero)
    hero.economy.turn_started(hero.speed_ft)
    assert not take(world, hero, RageOfTheWilds.ID, "eagle")


@pytest.mark.parametrize("animal", ["bear", "wolf"])
def test_no_bonus_action_without_the_eagle(animal: str) -> None:
    world, hero, _, _ = fight()
    take(world, hero, Rage.ID, animal)
    hero.economy.turn_started(hero.speed_ft)
    assert not take(world, hero, RageOfTheWilds.ID, "eagle")


def test_the_wolf_gives_an_ally_advantage(strike: Strike) -> None:
    world, hero, foe, ally = fight()
    # Before it, one d20: 8 + 6 = 14 misses.
    assert strike(ally, foe, [8]).outcome is Outcome.MISS
    take(world, hero, Rage.ID, "wolf")
    # The 9 of 2 and 9: 9 + 6 = 15 hits, for 5 + 3 = 8.
    assert strike(ally, foe, [2, 9, 5]).damage_dealt == 8
    # The 20 of 2 and 20: two d8 and the 3, 4 + 5 + 3 = 12.
    assert strike(ally, foe, [2, 20, 4, 5]).damage_dealt == 12
    end_rage(hero)
    assert strike(ally, foe, [8]).outcome is Outcome.MISS


def test_the_wolf_is_for_allies_against_enemies_within_5_feet(strike: Strike) -> None:
    world, hero, foe, ally = fight()
    take(world, hero, Rage.ID, "wolf")
    # Its own attack and the foe's on the ally, one d20 each: at level 3 the hero
    # has +5, so 9 + 5 = 14 misses, as the foe's 8 + 6 = 14 does.
    assert strike(hero, foe, [9]).outcome is Outcome.MISS
    assert strike(foe, ally, [8]).outcome is Outcome.MISS
    # 10 feet from the Barbarian, and 5 from the ally: one d20.
    foe.position = Cell(2, 1)
    assert hero.distance_to(foe) == 10
    assert strike(ally, foe, [8]).outcome is Outcome.MISS


def test_an_entry_for_rage_must_name_an_animal() -> None:
    with pytest.raises(AplLoadError, match="animal"):
        Apl([Entry(Rage.ID)], actions=ACTIONS, params=PARAMS)
    with pytest.raises(AplLoadError, match="tiger"):
        Apl(
            [Entry(Rage.ID, with_=(("animal", "tiger"),))],
            actions=ACTIONS,
            params=PARAMS,
        )


def test_the_profile_is_the_bear_s() -> None:
    feature = RageOfTheWilds(creature("Hero", level=3), tables=TABLES)
    # Every type but four, for as long as a Rage may last.
    assert RageOfTheWilds.BUFF_PROFILE.of(feature) == Perturbation(
        damage_taken=Resistance(
            frozenset(
                {
                    DamageType.ACID,
                    DamageType.BLUDGEONING,
                    DamageType.COLD,
                    DamageType.FIRE,
                    DamageType.LIGHTNING,
                    DamageType.PIERCING,
                    DamageType.POISON,
                    DamageType.SLASHING,
                    DamageType.THUNDER,
                }
            )
        ),
        duration=Duration.minutes(10),
    )
