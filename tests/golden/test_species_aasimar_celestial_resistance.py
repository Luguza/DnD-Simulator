"""Celestial Resistance (XPHB 186): "You have Resistance to Necrotic damage and Radiant
damage."

Everybody has 60 hit points.
"""

import pytest

from dndsim.engine.damage import resolve_damage
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.features.species.aasimar.celestial_resistance import CelestialResistance
from dndsim.rules.enums import DamageType
from golden_harness import ScriptedRngFactory
from interaction_fixtures import creature


@pytest.mark.parametrize(
    ("damage_type", "left"),
    [(DamageType.NECROTIC, 53), (DamageType.RADIANT, 53), (DamageType.FIRE, 45)],
)
def test_half_of_either_and_all_of_another(
    scripted_rng: ScriptedRngFactory, damage_type: DamageType, left: int
) -> None:
    hero = creature("Hero")
    hero.attach(CelestialResistance(hero))
    resolve_damage(hero, {damage_type: 15}, rng=scripted_rng([]))
    # 15 // 2 = 7, and 60 - 7; or 60 - 15.
    assert hero.hp == left


def test_the_profile() -> None:
    declared = CelestialResistance.BUFF_PROFILE
    assert declared.of(CelestialResistance(creature("Hero"))) == Perturbation(
        damage_taken=Resistance(frozenset({DamageType.NECROTIC, DamageType.RADIANT}))
    )
