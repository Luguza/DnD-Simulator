"""Vitality of the Tree (XPHB 56): "Vitality Surge. When you activate your Rage, you
gain a number of Temporary Hit Points equal to your Barbarian level. Life-Giving
Force. At the start of each of your turns while your Rage is active, you can choose
another creature within 10 feet of yourself to gain Temporary Hit Points. To
determine the number of Temporary Hit Points, roll a number of d6s equal to your Rage
Damage bonus, and add them together. If any of these Temporary Hit Points remain when
your Rage ends, they vanish."

The Barbarian is level 3 unless told otherwise, with a Rage Damage bonus of +2, and +3
from level 9 (XPHB 51). It enters its Rage on round 1; on a later turn it either
extends it with a Bonus Action or, idle, lets it end with that turn.
"""

from collections.abc import Sequence
from typing import Any

import pytest
from mastery_fixtures import HERO, at

from dndsim.actions.base import Action
from dndsim.apl.apl import Apl, Entry
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.engine.healing import grant_temp_hp
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.world_tree.vitality_of_the_tree import (
    VitalityOfTheTree,
)
from dndsim.rules.enums import DamageType
from interaction_fixtures import TABLES, creature


class Idle:
    """Takes nothing."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


def fight(
    *faces: int, level: int = 3, cell: int = 2, raging: bool = True, wants: bool = True
) -> tuple[World, Creature, Creature, Any]:
    """The Barbarian on round 1's turn, its ally at `cell`, and a policy that
    extends the Rage. `faces` are what the turns' starts roll."""
    hero = creature("Hero", level=level, ac=None)
    hero.initiative = HERO
    ally = creature("Ally", cell=cell)
    world = World(rng=ScriptedRng(faces))
    world.seat(hero, "heroes")
    world.seat(ally, "heroes")
    at(world, 1, HERO)
    rage, vitality = Rage(hero, tables=TABLES), VitalityOfTheTree(hero, tables=TABLES)
    hero.attach(rage)
    hero.attach(vitality)
    policy = Apl(
        [Entry(Rage.ID), *([Entry(VitalityOfTheTree.ID)] if wants else [])],
        actions=[Rage.ID, VitalityOfTheTree.ID],
        params={VitalityOfTheTree.ID: VitalityOfTheTree.PARAMS},
    ).bind(hero, world)
    hero.dispatcher.bind(gate=policy)
    hero.economy.turn_started(hero.speed_ft)
    if raging:
        rage.enter().execute(rng=ScriptedRng([]))
    return world, hero, ally, policy


def turn(world: World, hero: Creature, number: int, policy: Any) -> None:
    take_turn(world, hero, number, policy=policy, rng=ScriptedRng([]))


@pytest.mark.parametrize(("level", "held", "has"), [(3, 0, 3), (9, 0, 9), (3, 5, 5)])
def test_entering_the_rage_gives_the_barbarian_its_level(
    level: int, held: int, has: int
) -> None:
    world, hero, _, _ = fight(level=level, raging=False)
    hero.temp_hp = held
    for source in hero.dispatcher.sources():
        if isinstance(source, Rage):
            source.enter().execute(rng=ScriptedRng([]))
    # 3 at level 3 and 9 at level 9; temporary hit points do not add up, so 5 stay 5.
    assert hero.temp_hp == has


def test_each_turn_of_the_rage_gives_an_ally_2d6() -> None:
    world, hero, ally, policy = fight(4, 5, 6, 6)
    assert ally.temp_hp == 0
    turn(world, hero, 2, policy)
    # 4 + 5 = 9, and 6 + 6 = 12 in their place on the next turn.
    assert ally.temp_hp == 9
    turn(world, hero, 3, policy)
    assert ally.temp_hp == 12


def test_three_dice_from_level_9() -> None:
    world, hero, ally, policy = fight(1, 2, 4, level=9)
    turn(world, hero, 2, policy)
    # The Rage Damage bonus is +3: 1 + 2 + 4 = 7.
    assert ally.temp_hp == 7


def test_what_remains_vanishes_as_the_rage_ends() -> None:
    world, hero, ally, policy = fight(4, 5, 1, 1)
    turn(world, hero, 2, policy)
    # 5 of the 9 are lost, and 4 remain; the 60 hit points are whole.
    resolve_damage(ally, {DamageType.FIRE: 5}, rng=ScriptedRng([]))
    assert (ally.temp_hp, ally.hp) == (4, 60)
    # 1 + 1 = 2 are fewer than the 4, which stay; not extended, the Rage ends with
    # this turn. The Barbarian's own 3 are Vitality Surge's, and stay.
    turn(world, hero, 3, Idle())
    assert (ally.temp_hp, ally.hp) == (0, 60)
    assert hero.temp_hp == 3


def test_they_vanish_when_the_rage_ends_early() -> None:
    world, hero, ally, policy = fight(4, 5)
    turn(world, hero, 2, policy)
    hero.effects.apply(Incapacitated(hero))
    assert ally.temp_hp == 0


def test_a_pool_from_elsewhere_stays() -> None:
    world, hero, ally, policy = fight(4, 5)
    turn(world, hero, 2, policy)
    # 12 replace the 9, and are not this feature's.
    grant_temp_hp(ally, 12)
    hero.effects.apply(Incapacitated(hero))
    assert ally.temp_hp == 12

    world, hero, ally, policy = fight(4, 5)
    grant_temp_hp(ally, 9)
    turn(world, hero, 2, policy)
    # 9 are no more than the 9 it has, which it keeps.
    hero.effects.apply(Incapacitated(hero))
    assert ally.temp_hp == 9


def test_a_later_rage_takes_its_own_alone() -> None:
    world, hero, ally, policy = fight(4, 5)
    turn(world, hero, 2, policy)
    gone = Incapacitated(hero)
    hero.effects.apply(gone)
    hero.effects.remove(gone)
    grant_temp_hp(ally, 6)
    # Round 3 starts with no Rage, and enters one; its end takes nothing: 6.
    turn(world, hero, 3, policy)
    hero.effects.apply(Incapacitated(hero))
    assert ally.temp_hp == 6


@pytest.mark.parametrize("case", [{"cell": 3}, {"raging": False}, {"wants": False}])
def test_nothing_at_15_feet_out_of_a_rage_or_not_wanted(case: dict[str, Any]) -> None:
    world, hero, ally, _ = fight(**case)
    # No die is scripted, and none is rolled.
    turn(world, hero, 2, Idle())
    assert ally.temp_hp == 0
