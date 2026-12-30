"""Protective Field (XPHB 98): "When you or another creature you can see within 30 feet
of you takes damage, you can take a Reaction to expend one Psionic Energy Die, roll the
die, and reduce the damage taken by the number rolled plus your Intelligence modifier
(minimum reduction of 1), as you create a momentary shield of telekinetic force."

The Psi Warrior is level 5: six d8s, on the world's script, and Intelligence 16, +3.
The foe has Strength 16 and a greatsword: +6 against AC 15, so a 9 hits, for 2d6 + 3.
"""

import pytest
from mastery_fixtures import LATER
from psi_fixtures import bind, dice, one, psi, seated

from dndsim.apl.apl import Entry
from dndsim.conditions.invisible import Invisible
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.features.classes.fighter.psi_warrior.protective_field import (
    ProtectiveField,
)
from dndsim.features.classes.fighter.psi_warrior.psionic_power import (
    ENERGY,
    PsionicPower,
)
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import ActionCost, DamageType
from golden_harness import Strike
from interaction_fixtures import TABLES, Immune, Resists
from weapon_fixtures import GREATSWORD


def fight(
    *rolls: int,
    cell: int = 1,
    intelligence: int = 16,
    declines: bool = False,
    powered: bool = True,
    **chosen: str,
) -> tuple[Creature, Creature, Creature]:
    """The Psi Warrior, its ally at `cell`, and the foe beside the ally."""
    hero = psi(intelligence=intelligence)
    ally = one("Ally", cell=cell, seat=LATER)
    foe = one("Foe", strength=16, weapon=GREATSWORD)
    foe.position = Cell(cell, 1)
    world = seated([hero, ally], [foe], ScriptedRng(rolls))
    features = (PsionicPower, ProtectiveField) if powered else (ProtectiveField,)
    entry = Entry(ProtectiveField.ID, with_=tuple(chosen.items()))
    bind(hero, world, *features, entries=[] if declines else [entry])
    return hero, ally, foe


def ready(hero: Creature) -> bool:
    return hero.economy.can_spend(ActionCost.REACTION)


@pytest.mark.parametrize("own", [True, False])
@pytest.mark.parametrize(
    ("die", "dealt"),
    # 5 + 4 + 3 = 12, less 2 + 3; and less 8 + 3.
    [(2, 7), (8, 1)],
)
def test_a_hit_on_the_owner_or_an_ally_deals_less(
    strike: Strike, own: bool, die: int, dealt: int
) -> None:
    hero, ally, foe = fight(die)
    target = hero if own else ally
    assert strike(foe, target, [9, 5, 4]).damage_dealt == dealt
    assert target.hp == 60 - dealt
    assert dice(hero) == 5
    assert not ready(hero)


def test_no_less_than_none(strike: Strike) -> None:
    hero, _, foe = fight(8)
    # 1 + 1 + 3 = 5, less 11.
    assert strike(foe, hero, [9, 1, 1]).damage_dealt == 0
    assert hero.hp == 60


def test_the_die_is_not_doubled_by_a_critical_hit(strike: Strike) -> None:
    _, ally, foe = fight(8)
    # 6 + 6 + 5 + 5 + 3 = 25, less 8 + 3 = 14.
    assert strike(foe, ally, [20, 6, 6, 5, 5]).damage_dealt == 14


def test_a_reduction_of_1_at_least(strike: Strike) -> None:
    hero, _, foe = fight(1, intelligence=6)
    # 1 - 2 = -1, so 1: 12 - 1 = 11.
    assert strike(foe, hero, [9, 5, 4]).damage_dealt == 11


def test_before_resistance(strike: Strike) -> None:
    _, ally, foe = fight(2)
    ally.attach(Resists(ally, DamageType.SLASHING))
    # (12 - 5) / 2, rounded down.
    assert strike(foe, ally, [9, 5, 4]).damage_dealt == 3


def test_damage_of_any_source() -> None:
    hero, ally, _ = fight(2)
    # 20 Fire that nobody's attack deals, less 2 + 3.
    fire = {DamageType.FIRE: 20}
    assert resolve_damage(ally, fire, rng=ScriptedRng([])) == 15
    hero.economy.turn_started(30)
    # The last of the script is spent: a second would need a die.
    hero, _, _ = fight(4)
    # 20 - 7 = 13.
    assert resolve_damage(hero, fire, rng=ScriptedRng([])) == 13


def test_one_reaction_and_one_die_each_time(strike: Strike) -> None:
    hero, ally, foe = fight(2, 4)
    strike(foe, ally, [9, 5, 4])
    # No Reaction left: 12, whole.
    assert strike(foe, hero, [9, 5, 4]).damage_dealt == 12
    hero.economy.turn_started(30)
    # 12 - 7 = 5.
    assert strike(foe, hero, [9, 5, 4]).damage_dealt == 5
    assert dice(hero) == 4


def test_not_without_a_die_nor_when_not_wanted(strike: Strike) -> None:
    spent = fight()
    spent[0].resources.spend(ENERGY, 6)
    for hero, ally, foe in (spent, fight(declines=True), fight(powered=False)):
        for target in (hero, ally):
            # 5 + 4 + 3 = 12.
            assert strike(foe, target, [9, 5, 4]).damage_dealt == 12
        assert ready(hero)


@pytest.mark.parametrize(
    ("cell", "rolls", "dealt"),
    # 6 squares are 30 feet, 12 - 5 = 7; 7 are 35, whole.
    [(6, (2,), 7), (7, (), 12)],
)
def test_within_30_feet(
    strike: Strike, cell: int, rolls: tuple[int, ...], dealt: int
) -> None:
    hero, ally, foe = fight(*rolls, cell=cell)
    assert strike(foe, ally, [9, 5, 4]).damage_dealt == dealt
    assert ready(hero) is (not rolls)


def test_another_it_cannot_see_is_not_shielded(strike: Strike) -> None:
    hero, ally, foe = fight()
    ally.effects.apply(Invisible(ally))
    # Disadvantage, for the foe cannot see it either; 12, whole.
    assert strike(foe, ally, [9, 9, 5, 4]).damage_dealt == 12
    assert ready(hero)


def test_the_policy_says_whom_and_from_how_much(strike: Strike) -> None:
    # Not itself: 12, whole; and its ally: 12 - 5 = 7.
    hero, ally, foe = fight(2, own="0")
    assert strike(foe, hero, [9, 5, 4]).damage_dealt == 12
    assert strike(foe, ally, [9, 5, 4]).damage_dealt == 7
    # The foe alone, for once: the ally's 12, whole, and 20 - 5 = 15.
    hero, ally, foe = fight(2, creatures="enemies")
    assert strike(foe, ally, [9, 5, 4]).damage_dealt == 12
    fire = {DamageType.FIRE: 20}
    assert resolve_damage(foe, fire, rng=ScriptedRng([])) == 15
    # 5 + 4 + 3 = 12 is not worth it and 5 + 5 + 3 = 13 is: 13 - 5 = 8.
    hero, ally, foe = fight(2, least="13")
    assert strike(foe, ally, [9, 5, 4]).damage_dealt == 12
    assert strike(foe, ally, [9, 5, 5]).damage_dealt == 8


def test_no_die_goes_to_a_creature_that_takes_no_damage(strike: Strike) -> None:
    hero, ally, foe = fight()
    for target in (hero, ally):
        target.attach(Immune(target, DamageType.SLASHING))
        assert strike(foe, target, [9, 5, 4]).damage_dealt == 0
    # All six.
    assert ready(hero)
    assert dice(hero) == 6


def test_the_profile() -> None:
    hero = psi()
    held = ProtectiveField(hero, tables=TABLES)
    # 1d8 and Intelligence, off one creature within 30 feet.
    assert ProtectiveField.BUFF_PROFILE is not None
    assert ProtectiveField.BUFF_PROFILE.of(held) == Perturbation(
        damage_taken=Reduced(Amount(Dice(1, 8), 3)),
        targets="allies.within(30)",
        max_targets=1,
    )
