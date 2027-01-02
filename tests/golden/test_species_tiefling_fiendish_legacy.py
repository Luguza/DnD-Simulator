"""Fiendish Legacy (XPHB 197): Abyssal, "You have Resistance to Poison damage";
Chthonic, "You have Resistance to Necrotic damage"; Infernal, "You have Resistance to
Fire damage". Resistance halves the damage, rounded down. The spells are
`FiendishLegacy.NEEDS_HOOK`.
"""

import pytest
from gate_fixtures import hero_of

from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.damage import resolve_damage
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.features.species.tiefling.fiendish_legacy import FiendishLegacy
from dndsim.rules.enums import DamageType


def tiefling(legacy: str) -> Creature:
    hero = hero_of(5)
    hero.attach(FiendishLegacy(hero, lineage=legacy))
    return hero


@pytest.mark.parametrize(
    ("legacy", "resisted"),
    [
        ("Abyssal", DamageType.POISON),
        ("Chthonic", DamageType.NECROTIC),
        ("Infernal", DamageType.FIRE),
    ],
)
def test_half_of_its_damage_and_all_of_any_other(
    legacy: str, resisted: DamageType
) -> None:
    for damage_type in DamageType:
        taken = resolve_damage(tiefling(legacy), {damage_type: 11}, rng=ScriptedRng([]))
        # 11 // 2 = 5, or the 11.
        assert taken == (5 if damage_type is resisted else 11)


def test_half_of_its_share_of_mixed_damage() -> None:
    mixed = {DamageType.FIRE: 7, DamageType.SLASHING: 6}
    # 7 // 2 + 6.
    assert resolve_damage(tiefling("Infernal"), mixed, rng=ScriptedRng([])) == 9


def test_the_profile() -> None:
    feature = FiendishLegacy(hero_of(5), lineage="Chthonic")
    # Necrotic damage alone.
    assert FiendishLegacy.BUFF_PROFILE.of(feature) == Perturbation(
        damage_taken=Resistance(frozenset({DamageType.NECROTIC}))
    )
