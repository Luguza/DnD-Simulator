"""Guarded Mind (XPHB 99): "You have Resistance to Psychic damage. Moreover, if you
start your turn with the Charmed or Frightened condition, you can expend a Psionic
Energy Die (no action required) and end every effect on yourself giving you those
conditions."

The Psi Warrior is level 10, with eight dice (XPHB 98).
"""

from collections.abc import Sequence
from typing import Any

import pytest
from psi_fixtures import bind, dice, one, psi, seated

from dndsim.actions.base import Action
from dndsim.apl.apl import Entry
from dndsim.conditions.charmed import Charmed
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.poisoned import Poisoned
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.engine.turn import take_turn
from dndsim.engine.world import World
from dndsim.features.classes.fighter.psi_warrior.guarded_mind import GuardedMind
from dndsim.features.classes.fighter.psi_warrior.psionic_power import (
    ENERGY,
    PsionicPower,
)
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.rules.enums import Condition, DamageType

CHARMED, FRIGHTENED = Condition.CHARMED, Condition.FRIGHTENED


class Idle:
    """Takes nothing."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


def fight(
    *, declines: bool = False, powered: bool = True
) -> tuple[World, Creature, Creature]:
    hero, foe = psi(level=10), one("Foe", cell=1)
    world = seated([hero], [foe])
    features = (PsionicPower, GuardedMind)
    entries = [] if declines else [Entry(GuardedMind.ID)]
    bind(hero, world, *features[not powered :], entries=entries)
    return world, hero, foe


def turn(world: World, hero: Creature) -> None:
    take_turn(world, hero, 2, policy=Idle(), rng=ScriptedRng([]))


@pytest.mark.parametrize(
    ("damage_type", "taken"),
    # 13 / 2, rounded down; and 13.
    [(DamageType.PSYCHIC, 6), (DamageType.FORCE, 13)],
)
def test_resistance_to_psychic_damage(damage_type: DamageType, taken: int) -> None:
    _, hero, _ = fight()
    assert resolve_damage(hero, {damage_type: 13}, rng=ScriptedRng([])) == taken


def test_one_die_ends_every_such_effect_and_no_other() -> None:
    world, hero, foe = fight()
    other = one("Other", cell=2)
    world.seat(other, "foes")
    for effect in (
        Charmed(hero, caster=foe),
        Frightened(hero, caster=foe),
        Frightened(hero, caster=other),
        Poisoned(hero),
    ):
        hero.effects.apply(effect)
    turn(world, hero)
    assert hero.conditions == {Condition.POISONED}
    # 8 - 1 = 7.
    assert dice(hero) == 7


def test_not_before_its_turn_starts() -> None:
    world, hero, foe = fight()
    hero.effects.apply(Charmed(hero, caster=foe))
    turn(world, foe)
    # All eight.
    assert hero.has_condition(CHARMED)
    assert dice(hero) == 8


def test_no_die_goes_on_neither_condition() -> None:
    world, hero, _ = fight()
    hero.effects.apply(Poisoned(hero))
    turn(world, hero)
    # All eight.
    assert hero.has_condition(Condition.POISONED)
    assert dice(hero) == 8


def test_not_without_a_die_nor_when_not_wanted() -> None:
    spent = fight()
    spent[1].resources.spend(ENERGY, 8)
    for world, hero, foe in (spent, fight(declines=True), fight(powered=False)):
        hero.effects.apply(Frightened(hero, caster=foe))
        turn(world, hero)
        assert hero.has_condition(FRIGHTENED)


def test_the_profile() -> None:
    # Psychic, and nothing else.
    assert GuardedMind.BUFF_PROFILE is not None
    assert GuardedMind.BUFF_PROFILE.of(GuardedMind(psi(level=10))) == Perturbation(
        damage_taken=Resistance(frozenset({DamageType.PSYCHIC}))
    )
