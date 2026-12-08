"""Rage (XPHB 51, "Rage"): its uses, its damage, its resistance, and its end.

The Barbarian is level 1 with Strength 16: +3, proficiency +2, a greatsword for
2d6 + 3 slashing, Rage Damage +2 and 2 Rages (XPHB Barbarian Features table).
The dummy has AC 15 and 40 hit points.
"""

from types import MappingProxyType
from typing import Final

import pytest

from dndsim.conditions.incapacitated import Incapacitated
from dndsim.content.tables import ClassTable
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock, Weapon
from dndsim.engine.damage import resolve_damage
from dndsim.features.base import Tables
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.rules.enums import Ability, ActionCost, DamageType, Outcome
from golden_harness import Strike
from weapon_fixtures import DAGGER, GREATSWORD

WEAPON: Final = "engine.attack"
RAGING: Final = Raging.ID

TABLES: Final[Tables] = MappingProxyType(
    {
        # XPHB Barbarian Features table, levels 1-20.
        ("Barbarian", None): ClassTable(
            "Barbarian",
            MappingProxyType(
                {
                    "Rages": (
                        2,
                        2,
                        3,
                        3,
                        3,
                        4,
                        4,
                        4,
                        4,
                        4,
                        4,
                        5,
                        5,
                        5,
                        5,
                        5,
                        6,
                        6,
                        6,
                        6,
                    ),
                    "Rage Damage": (2,) * 8 + (3,) * 7 + (4,) * 5,
                }
            ),
            None,
        )
    }
)


def barbarian(
    *, level: int = 1, weapon: Weapon = GREATSWORD, dexterity: int = 10
) -> tuple[Creature, Rage]:
    scores = dict.fromkeys(Ability, 10) | {
        Ability.STRENGTH: 16,
        Ability.DEXTERITY: dexterity,
    }
    creature = Creature(
        name="Barbarian",
        stats=StatBlock(abilities=MappingProxyType(scores), max_hp=40, level=level),
        position=Cell(0, 0),
        weapon=weapon,
    )
    rage = Rage(creature, tables=TABLES)
    creature.attach(rage)
    return creature, rage


def enter(creature: Creature, rage: Rage) -> None:
    """Hand over a Bonus Action and take Rage with it."""
    creature.economy.grant(ActionCost.BONUS_ACTION)
    rage.enter().execute(rng=ScriptedRng([]))


def raging(creature: Creature) -> list[Raging]:
    return [effect for effect in creature.effects if isinstance(effect, Raging)]


def dummy() -> Creature:
    return Creature(
        name="Dummy",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)), max_hp=40
        ),
        position=Cell(1, 0),
        armour=Armour.natural(15),
    )


@pytest.mark.parametrize(
    ("level", "rages"), [(1, 2), (3, 3), (6, 4), (12, 5), (17, 6), (20, 6)]
)
def test_the_rages_column_sets_the_uses(level: int, rages: int) -> None:
    creature, _ = barbarian(level=level)
    assert creature.resources[Rage.ID].current == rages


def test_a_strength_hit_adds_the_rage_damage(strike: Strike) -> None:
    creature, rage = barbarian()
    enter(creature, rage)
    # 10 + 3 + 2 = 15 hits AC 15; greatsword 4 + 5 + 3 = 12; Rage Damage +2.
    struck = strike(creature, dummy(), [10, 4, 5])
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 12, RAGING: 2}
    assert struck.damage_dealt == 14


def test_the_rage_damage_column_rises_at_ninth_level(strike: Strike) -> None:
    creature, rage = barbarian(level=9)
    enter(creature, rage)
    # Proficiency +4 at 9: 8 + 3 + 4 = 15 hits; 1 + 1 + 3 = 5; Rage Damage +3.
    struck = strike(creature, dummy(), [8, 1, 1])
    assert struck.parts_by_source == {WEAPON: 5, RAGING: 3}
    assert struck.damage_dealt == 8


def test_a_critical_hit_does_not_double_the_rage_damage(strike: Strike) -> None:
    creature, rage = barbarian()
    enter(creature, rage)
    # Greatsword 4d6 of 2s = 8, + 3 = 11; Rage Damage is a bonus, not dice: +2.
    struck = strike(creature, dummy(), [20, 2, 2, 2, 2])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 11, RAGING: 2}
    assert struck.damage_dealt == 13


def test_a_dexterity_attack_takes_no_rage_damage(strike: Strike) -> None:
    creature, rage = barbarian(weapon=DAGGER, dexterity=18)
    enter(creature, rage)
    # Finesse takes Dexterity +4: 9 + 4 + 2 = 15 hits; 1d4 (3) + 4 = 7. Rage
    # Damage is "When you make an attack using Strength": nothing.
    struck = strike(creature, dummy(), [9, 3])
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 7}
    assert struck.damage_dealt == 7


def test_no_rage_no_rage_damage(strike: Strike) -> None:
    creature, _ = barbarian()
    # 10 + 5 = 15 hits; 4 + 5 + 3 = 12 and nothing else.
    struck = strike(creature, dummy(), [10, 4, 5])
    assert struck.parts_by_source == {WEAPON: 12}


@pytest.mark.parametrize(
    ("damage_type", "taken"),
    [
        (DamageType.SLASHING, 4),
        (DamageType.PIERCING, 4),
        (DamageType.BLUDGEONING, 4),
        (DamageType.FIRE, 9),
    ],
)
def test_rage_resists_bludgeoning_piercing_and_slashing(
    damage_type: DamageType, taken: int
) -> None:
    creature, rage = barbarian()
    enter(creature, rage)
    # Resistance halves, rounding down: 9 // 2 = 4; Fire is not resisted: 9.
    assert resolve_damage(creature, {damage_type: 9}, rng=ScriptedRng([])) == taken
    assert creature.hp == 40 - taken


def test_entering_spends_a_use_and_extending_spends_none() -> None:
    creature, rage = barbarian()
    enter(creature, rage)
    assert creature.resources[Rage.ID].current == 1
    assert len(raging(creature)) == 1
    # "Take a Bonus Action to extend your Rage": the Bonus Action, not a use.
    enter(creature, rage)
    assert creature.resources[Rage.ID].current == 1
    assert len(raging(creature)) == 1
    assert not creature.economy.can_spend(ActionCost.BONUS_ACTION)


def test_with_no_uses_left_rage_cannot_be_entered() -> None:
    creature, rage = barbarian()
    creature.resources.spend(Rage.ID, 2)
    creature.economy.grant(ActionCost.BONUS_ACTION)
    assert not rage.enter().is_legal()


def test_incapacitated_ends_the_rage() -> None:
    creature, rage = barbarian()
    enter(creature, rage)
    creature.effects.apply(Incapacitated(creature))
    # The Rage has ended: 9 slashing is no longer resisted.
    assert resolve_damage(creature, {DamageType.SLASHING: 9}, rng=ScriptedRng([])) == 9
    assert raging(creature) == []


def test_a_rage_ended_by_incapacitation_stays_ended() -> None:
    creature, rage = barbarian()
    enter(creature, rage)
    incapacitated = Incapacitated(creature)
    creature.effects.apply(incapacitated)
    creature.effects.remove(incapacitated)
    # "ends early if you ... have the Incapacitated condition": once had, it
    # has ended, and 9 slashing afterwards is taken whole.
    assert raging(creature) == []
    assert resolve_damage(creature, {DamageType.SLASHING: 9}, rng=ScriptedRng([])) == 9
