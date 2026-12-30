"""Sneak Attack (XPHB 128): the Sneak Attack column's d6s on a hit with
Advantage, or with an ally beside the target, and a Finesse or Ranged weapon,
once per turn, in the weapon's type.

The Rogue is level 5 with Dexterity 16: +3, proficiency +3, Sneak Attack 3d6
(XPHB Rogue Features table). A rapier hits for 1d8 + 3 piercing. The dummy has
AC 15 and 60 hit points. With Advantage the higher of the first two d20s is
the roll (XPHB "Advantage").
"""

from types import MappingProxyType
from typing import Final

import pytest

from dndsim.conditions.base import Condition
from dndsim.conditions.incapacitated import Incapacitated
from dndsim.conditions.paralyzed import Paralyzed
from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.world import World
from dndsim.features.base import Tables
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.hooks.contexts import AttackDeclaredContext, IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, DamageType, Outcome
from golden_harness import Strike
from weapon_fixtures import GREATSWORD, LONGBOW, RAPIER

WEAPON: Final = "engine.attack"
SNEAK: Final = SneakAttack.ID

TABLES: Final[Tables] = MappingProxyType(
    {
        # XPHB Rogue Features table: Sneak Attack is ceil(level / 2) d6.
        ("Rogue", None): ClassTable(
            "Rogue",
            MappingProxyType(
                {"Sneak Attack": tuple(Dice((lv + 1) // 2, 6) for lv in range(1, 21))}
            ),
            None,
        )
    }
)


class Unseen(HookSource):
    """Gives its owner's attacks Advantage."""

    __slots__ = ()

    ID = "test.unseen"

    @hook("on_declare_attack")
    def advantage(self, ctx: AttackDeclaredContext) -> R:
        ctx.grant_advantage("test.unseen")
        return R.APPLIED


class Hindered(HookSource):
    """Gives its owner's attacks Disadvantage."""

    __slots__ = ()

    ID = "test.hindered"

    @hook("on_declare_attack")
    def disadvantage(self, ctx: AttackDeclaredContext) -> R:
        ctx.impose_disadvantage("test.hindered")
        return R.APPLIED


class PiercingResistant(HookSource):
    """Resistance to Piercing damage, on the creature it is attached to."""

    __slots__ = ()

    ID = "test.piercing_resistant"

    @hook("on_incoming_damage")
    def resist(self, ctx: IncomingDamageContext) -> R:
        ctx.add_resistance(DamageType.PIERCING)
        return R.APPLIED


def rogue(
    *, weapon: Weapon = RAPIER, advantage: bool = True, strength: int = 10
) -> Creature:
    scores = dict.fromkeys(Ability, 10) | {
        Ability.DEXTERITY: 16,
        Ability.STRENGTH: strength,
    }
    creature = Creature(
        name="Rogue",
        stats=StatBlock(abilities=MappingProxyType(scores), max_hp=33, level=5),
        position=Cell(0, 0),
        weapon=weapon,
    )
    creature.attach(SneakAttack(creature, tables=TABLES))
    if advantage:
        creature.attach(Unseen(creature))
    return creature


def dummy(cells: int = 1) -> Creature:
    return Creature(
        name="Dummy",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)), max_hp=60
        ),
        position=Cell(cells, 0),
        armour=Armour.natural(15),
    )


def flanked(
    attacker: Creature, target: Creature, *, cell: Cell, side: str = "rogues"
) -> tuple[Creature, World]:
    """Seat the two on opposite sides, and a third creature at `cell` on
    `side`; returns the third and the world."""
    third = dummy()
    third.position = cell
    world = World()
    world.seat(attacker, "rogues")
    world.seat(target, "dummies")
    world.seat(third, side)
    return third, world


def test_a_hit_with_advantage_and_a_finesse_weapon_adds_the_dice(
    strike: Strike,
) -> None:
    # max(2, 12) + 6 = 18 hits; rapier 5 + 3 = 8; Sneak Attack 3d6: 4 + 5 + 6.
    struck = strike(rogue(), dummy(), [2, 12, 5, 4, 5, 6])
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert struck.damage_dealt == 23


def test_a_critical_hit_doubles_the_sneak_attack_dice(strike: Strike) -> None:
    # Rapier 2d8 of 1s + 3 = 5; Sneak Attack 6d6 of 2s = 12.
    struck = strike(rogue(), dummy(), [20, 1] + [1, 1] + [2] * 6)
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 5, SNEAK: 12}
    assert struck.damage_dealt == 17


def test_without_advantage_there_is_no_sneak_attack(strike: Strike) -> None:
    # 12 + 6 = 18 hits; rapier 5 + 3 = 8, and nothing else.
    struck = strike(rogue(advantage=False), dummy(), [12, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_advantage_cancelled_by_disadvantage_has_no_sneak_attack(
    strike: Strike,
) -> None:
    attacker = rogue()
    attacker.attach(Hindered(attacker))
    # Both cancel: one d20, 12 + 6 = 18 hits; rapier 5 + 3 = 8 alone.
    struck = strike(attacker, dummy(), [12, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_a_weapon_neither_finesse_nor_ranged_has_no_sneak_attack(
    strike: Strike,
) -> None:
    # Strength 13, so the Heavy greatsword costs nothing: max(3, 11) + 1 + 3 =
    # 15 hits; 2 + 2 + 1 = 5.
    struck = strike(rogue(weapon=GREATSWORD, strength=13), dummy(), [3, 11, 2, 2])
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 5}


def test_a_ranged_weapon_has_sneak_attack(strike: Strike) -> None:
    shooter, target = rogue(weapon=LONGBOW), dummy(cells=6)
    world = World()
    world.seat(shooter, "rogues")
    world.seat(target, "dummies")
    # 30 feet, inside 150: max(12, 1) + 6 = 18 hits; 1d8 (7) + 3 = 10; 3d6 = 6.
    struck = strike(shooter, target, [12, 1, 7, 1, 2, 3], world=world)
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 10, SNEAK: 6}


def test_a_miss_has_no_sneak_attack(strike: Strike) -> None:
    # max(2, 5) + 6 = 11 misses AC 15.
    struck = strike(rogue(), dummy(), [2, 5])
    assert struck == (Outcome.MISS, 0, {})


def test_sneak_attack_is_once_per_turn_any_turn(strike: Strike) -> None:
    attacker, target = rogue(), dummy()
    # Two hits on one turn: 8 + 15 the first time, the rapier's 8 alone after.
    first = strike(attacker, target, [12, 12, 5, 4, 5, 6])
    second = strike(attacker, target, [12, 12, 5])
    assert first.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert second.parts_by_source == {WEAPON: 8}
    # "Once per turn", and another creature's turn is a turn: 8 + 3 = 11.
    attacker.dispatcher.resets.turn_started(own=False)
    third = strike(attacker, target, [12, 12, 5, 1, 1, 1])
    assert third.parts_by_source == {WEAPON: 8, SNEAK: 3}


def test_a_hit_that_cannot_sneak_attack_does_not_use_up_the_turn(
    strike: Strike,
) -> None:
    attacker, target = rogue(strength=13), dummy()
    # Greatsword: max(12, 12) + 1 + 3 = 16 hits for 2 + 2 + 1 = 5, no Sneak Attack;
    # then the rapier on the same turn still has it: 8 + 4 + 5 + 6 = 23.
    first = strike(attacker, target, [12, 12, 2, 2], weapon=GREATSWORD)
    second = strike(attacker, target, [12, 12, 5, 4, 5, 6])
    assert first.parts_by_source == {WEAPON: 5}
    assert second.parts_by_source == {WEAPON: 8, SNEAK: 15}


def test_the_dice_are_the_weapons_damage_type(strike: Strike) -> None:
    target = dummy()
    target.attach(PiercingResistant(target))
    # Rapier 8 + Sneak Attack 15 = 23, all Piercing, resisted: 23 // 2 = 11.
    struck = strike(rogue(), target, [12, 12, 5, 4, 5, 6])
    assert struck.total_damage == 23
    assert struck.damage_dealt == 11


def test_an_ally_beside_the_target_stands_in_for_advantage(strike: Strike) -> None:
    attacker, target = rogue(advantage=False), dummy()
    flanked(attacker, target, cell=Cell(2, 0))
    # 12 + 6 = 18 hits; rapier 5 + 3 = 8; Sneak Attack 3d6: 4 + 5 + 6 = 15.
    struck = strike(attacker, target, [12, 5, 4, 5, 6])
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 15}
    assert struck.damage_dealt == 23


def test_a_ranged_sneak_attack_needs_the_ally_by_the_target(strike: Strike) -> None:
    attacker, target = rogue(weapon=LONGBOW, advantage=False), dummy(cells=6)
    ally, world = flanked(attacker, target, cell=Cell(7, 1))
    # 12 + 6 = 18 hits at 30 feet; 1d8 (7) + 3 = 10; 3d6 of 1, 2, 3 = 6.
    beside = strike(attacker, target, [12, 7, 1, 2, 3], world=world)
    assert beside.parts_by_source == {WEAPON: 10, SNEAK: 6}
    # A new turn, the ally beside the Rogue instead: the longbow's 10 alone.
    attacker.dispatcher.resets.turn_started(own=False)
    ally.position = Cell(0, 1)
    away = strike(attacker, target, [12, 7], world=world)
    assert away.parts_by_source == {WEAPON: 10}


@pytest.mark.parametrize("condition", [Incapacitated, Paralyzed])
def test_an_incapacitated_ally_is_no_help(
    strike: Strike, condition: type[Condition]
) -> None:
    attacker, target = rogue(advantage=False), dummy()
    ally, _ = flanked(attacker, target, cell=Cell(2, 0))
    ally.effects.apply(condition(ally))
    # 12 + 6 = 18 hits; rapier 5 + 3 = 8 alone.
    struck = strike(attacker, target, [12, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_an_ally_ten_feet_from_the_target_is_no_help(strike: Strike) -> None:
    attacker, target = rogue(advantage=False), dummy()
    # The target is at (1, 0): (3, 0) is two squares, 10 feet, away.
    flanked(attacker, target, cell=Cell(3, 0))
    struck = strike(attacker, target, [12, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_an_enemy_beside_the_target_is_no_help(strike: Strike) -> None:
    # The weapon's 5 + 3 = 8 alone.
    attacker, target = rogue(advantage=False), dummy()
    flanked(attacker, target, cell=Cell(2, 0), side="dummies")
    struck = strike(attacker, target, [12, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_the_rogue_beside_the_target_is_not_its_own_ally(strike: Strike) -> None:
    # The weapon's 5 + 3 = 8 alone.
    attacker, target = rogue(advantage=False), dummy()
    world = World()
    world.seat(attacker, "rogues")
    world.seat(target, "dummies")
    struck = strike(attacker, target, [12, 5])
    assert struck.parts_by_source == {WEAPON: 8}


def test_disadvantage_rules_out_the_allys_help(strike: Strike) -> None:
    attacker, target = rogue(advantage=False), dummy()
    attacker.attach(Hindered(attacker))
    flanked(attacker, target, cell=Cell(2, 0))
    # min(12, 14) + 6 = 18 hits; rapier 5 + 3 = 8 alone.
    struck = strike(attacker, target, [12, 14, 5])
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 8}


def test_cancelled_disadvantage_leaves_the_allys_help(strike: Strike) -> None:
    attacker, target = rogue(), dummy()
    attacker.attach(Hindered(attacker))
    flanked(attacker, target, cell=Cell(2, 0))
    # Both cancel, leaving neither: one d20, 12 + 6 = 18 hits; 8 + 15 = 23.
    struck = strike(attacker, target, [12, 5, 4, 5, 6])
    assert struck.parts_by_source == {WEAPON: 8, SNEAK: 15}


def test_an_ally_does_not_waive_the_weapon(strike: Strike) -> None:
    attacker = rogue(weapon=GREATSWORD, advantage=False, strength=13)
    target = dummy()
    flanked(attacker, target, cell=Cell(2, 0))
    # Greatsword off Strength 13: 12 + 1 + 3 = 16 hits; 2 + 2 + 1 = 5 alone.
    struck = strike(attacker, target, [12, 2, 2])
    assert struck.parts_by_source == {WEAPON: 5}
