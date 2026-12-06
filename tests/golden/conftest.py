"""The golden harness: scripted dice, the unit of work they fix, and what each
source contributed to a damage roll. `docs/decisions.md` § w3a."""

import sys
from collections.abc import Iterable, Iterator

import pytest

from dndsim.core import rng as rng_module
from dndsim.core.rng import ScriptedRng
from dndsim.engine import damage
from dndsim.hooks.contexts import DamagePart
from dndsim.rules.enums import DamageType


class Script:
    """Makes the `ScriptedRng`s a golden runs on, and remembers each one."""

    def __init__(self) -> None:
        self._made: list[ScriptedRng] = []

    def __call__(self, faces: Iterable[int]) -> ScriptedRng:
        rng = ScriptedRng(faces)
        self._made.append(rng)
        return rng

    def unconsumed(self) -> list[int]:
        """How many faces each generator made so far has left unread."""
        return [rng.remaining for rng in self._made]


@pytest.fixture
def scripted_rng() -> Iterator[Script]:
    """`scripted_rng(faces)` is a `ScriptedRng`; the test fails unless every
    face it was given has been read by the end."""
    script = Script()
    yield script
    assert not any(script.unconsumed()), (
        f"scripted faces left unread: {script.unconsumed()}; the run did less "
        "work than the golden scripted"
    )


@pytest.fixture(autouse=True)
def _no_drawn_dice(monkeypatch: pytest.MonkeyPatch) -> None:
    """A golden that builds a `MersenneRng` raises at the construction."""

    def refuse(self: object, seed: int) -> None:
        raise AssertionError(
            f"a golden drew dice from MersenneRng({seed}); script them with "
            "the `scripted_rng` fixture"
        )

    monkeypatch.setattr(rng_module.MersenneRng, "__init__", refuse)


@pytest.fixture
def parts_by_source(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, int]]:
    """One entry per damage roll, in order: each source's rolled amount, before
    any defence. Fills as the test runs."""
    rolls: list[dict[str, int]] = []
    roll_damage = damage.roll_damage

    def recording(
        parts: Iterable[DamagePart],
        *,
        rng: rng_module.Rng,
        base_type: DamageType,
        critical: bool,
    ) -> dict[DamageType, int]:
        amounts: dict[DamageType, int] = {}
        by_source: dict[str, int] = {}
        for part in parts:
            one = roll_damage((part,), rng=rng, base_type=base_type, critical=critical)
            for damage_type, amount in one.items():
                amounts[damage_type] = amounts.get(damage_type, 0) + amount
                by_source[part.source] = by_source.get(part.source, 0) + amount
        rolls.append(by_source)
        return amounts

    callers = [
        module
        for name, module in sys.modules.items()
        if name.startswith("dndsim.")
        and getattr(module, "roll_damage", None) is roll_damage
    ]
    assert callers, "nothing imports `roll_damage`: the recorder sees no roll"
    for module in callers:
        monkeypatch.setattr(module, "roll_damage", recording)
    return rolls
