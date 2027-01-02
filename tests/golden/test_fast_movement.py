"""Fast Movement (XPHB 53): "Your speed increases by 10 feet while you aren't wearing
Heavy armor."

The Barbarian has a Speed of 30 feet.
"""

from types import MappingProxyType

import pytest

from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour, StatBlock
from dndsim.features.classes.barbarian.brutal_effects import Hamstrung
from dndsim.features.classes.barbarian.fast_movement import FastMovement
from dndsim.rules.enums import Ability
from weapon_fixtures import BREASTPLATE, CHAIN_MAIL, LEATHER_ARMOR


def barbarian(armour: Armour = UNARMOURED) -> Creature:
    owner = Creature(
        name="Barbarian",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 14)), max_hp=40, level=5
        ),
        position=Cell(0, 0),
        armour=armour,
    )
    owner.attach(FastMovement(owner))
    return owner


@pytest.mark.parametrize(
    ("armour", "speed"),
    [(UNARMOURED, 40), (LEATHER_ARMOR, 40), (BREASTPLATE, 40), (CHAIN_MAIL, 30)],
)
def test_ten_feet_more_out_of_heavy_armour(armour: Armour, speed: int) -> None:
    # 30 + 10 = 40, or 30 in Heavy armor.
    owner = barbarian(armour)
    assert owner.speed_ft == speed
    # What a turn's movement and a Dash are.
    assert owner.pace_ft == speed


def test_it_follows_the_armour_worn() -> None:
    owner = barbarian(CHAIN_MAIL)
    owner.armour = BREASTPLATE
    # 30 + 10 = 40.
    assert owner.speed_ft == 40
    owner.armour = CHAIN_MAIL
    assert owner.speed_ft == 30


def test_it_adds_to_what_takes_speed_off() -> None:
    owner = barbarian()
    owner.effects.apply(Hamstrung(owner))
    # 30 + 10 - 15 = 25.
    assert owner.speed_ft == 25
