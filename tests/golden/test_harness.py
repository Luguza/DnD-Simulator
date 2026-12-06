"""The golden harness holds the run to its script (`docs/decisions.md` § w3a)."""

from collections.abc import Iterable
from typing import Protocol

import pytest

from dndsim.core.dice import Dice
from dndsim.core.rng import MersenneRng, ScriptedRng
from dndsim.engine import attack, damage
from dndsim.engine.damage import roll_damage
from dndsim.hooks.contexts import DamagePart
from dndsim.rules.enums import DamageType


class Script(Protocol):
    def __call__(self, faces: Iterable[int]) -> ScriptedRng: ...

    def unconsumed(self) -> list[int]: ...


PARTS = (
    DamagePart(Dice(1, 4), 3, None, "engine.attack"),
    DamagePart(Dice(3, 6), 0, None, "rogue.sneak_attack"),
    DamagePart(None, 2, DamageType.FIRE, "item.flame_tongue"),
)


def test_unread_faces_are_what_the_teardown_refuses(scripted_rng: Script) -> None:
    first, second = scripted_rng([3, 4]), scripted_rng([5])
    first.roll(6)
    assert scripted_rng.unconsumed() == [1, 1]
    first.roll(6)
    second.roll(6)
    assert scripted_rng.unconsumed() == [0, 0]


def test_a_golden_cannot_draw_dice() -> None:
    with pytest.raises(AssertionError, match="scripted_rng"):
        MersenneRng(0)


def test_each_source_is_credited_with_what_it_rolled(
    scripted_rng: Script, parts_by_source: list[dict[str, int]]
) -> None:
    # Dagger 1d4 -> 3 + DEX 3 = 6; Sneak Attack 3d6 -> 4 + 5 + 6 = 15; fire 2.
    amounts = damage.roll_damage(
        PARTS,
        rng=scripted_rng([3, 4, 5, 6]),
        base_type=DamageType.PIERCING,
        critical=False,
    )
    assert amounts == {DamageType.PIERCING: 21, DamageType.FIRE: 2}
    assert parts_by_source == [
        {"engine.attack": 6, "rogue.sneak_attack": 15, "item.flame_tongue": 2}
    ]


def test_the_recorder_rolls_what_the_engine_rolls(
    scripted_rng: Script, parts_by_source: list[dict[str, int]]
) -> None:
    # A Critical Hit doubles the dice and not the flat: 2d4 -> 3 + 1, + 3 = 7;
    # 6d6 -> 1 + 2 + 3 + 4 + 5 + 6 = 21; fire 2.
    faces = [3, 1, 1, 2, 3, 4, 5, 6]
    piercing = DamageType.PIERCING
    recorded = damage.roll_damage(
        PARTS, rng=scripted_rng(faces), base_type=piercing, critical=True
    )
    engine = roll_damage(
        PARTS, rng=scripted_rng(faces), base_type=piercing, critical=True
    )
    assert recorded == engine == {piercing: 28, DamageType.FIRE: 2}
    assert vars(attack)["roll_damage"] is damage.roll_damage
    assert parts_by_source == [
        {"engine.attack": 7, "rogue.sneak_attack": 21, "item.flame_tongue": 2}
    ]
