"""Damage Resistance (XPHB 187): "You have Resistance to the damage type determined by
your Draconic Ancestry trait." Black: Acid. Blue: Lightning. Brass: Fire. Bronze:
Lightning. Copper: Acid. Gold: Fire. Green: Poison. Red: Fire. Silver: Cold. White:
Cold.

Everybody has 60 hit points.
"""

import pytest

from dndsim.engine.damage import resolve_damage
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.features.species.dragonborn.damage_resistance import DamageResistance
from dndsim.rules.enums import DamageType
from golden_harness import ScriptedRngFactory
from interaction_fixtures import creature


@pytest.mark.parametrize(
    ("dragon", "damage_type"),
    [
        ("Black", DamageType.ACID),
        ("Blue", DamageType.LIGHTNING),
        ("Brass", DamageType.FIRE),
        ("Bronze", DamageType.LIGHTNING),
        ("Copper", DamageType.ACID),
        ("Gold", DamageType.FIRE),
        ("Green", DamageType.POISON),
        ("Red", DamageType.FIRE),
        ("Silver", DamageType.COLD),
        ("White", DamageType.COLD),
    ],
)
def test_half_of_the_dragon_s_type(
    scripted_rng: ScriptedRngFactory, dragon: str, damage_type: DamageType
) -> None:
    hero = creature("Hero")
    hero.attach(DamageResistance(hero, lineage=dragon))
    resolve_damage(hero, {damage_type: 15}, rng=scripted_rng([]))
    # 60 - 15 // 2.
    assert hero.hp == 53


def test_all_of_another(scripted_rng: ScriptedRngFactory) -> None:
    hero = creature("Hero")
    hero.attach(DamageResistance(hero, lineage="Red"))
    resolve_damage(hero, {DamageType.COLD: 15}, rng=scripted_rng([]))
    # 60 - 15.
    assert hero.hp == 45


def test_the_profile() -> None:
    feature = DamageResistance(creature("Hero"), lineage="Green")
    assert DamageResistance.BUFF_PROFILE.of(feature) == Perturbation(
        damage_taken=Resistance(frozenset({DamageType.POISON}))
    )
