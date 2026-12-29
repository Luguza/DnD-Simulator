"""The golden harness: scripted dice, one attack, damage by source, for
`tests/golden/` and `tests/interaction/`.

A golden asserts exact integers, so its unit of work is fixed by its script:
every generator `scripted_rng` hands out must be consumed to the last face by
the end of the test, and `strike` resolves exactly one attack
(`docs/decisions.md` § w3a).
"""

from collections.abc import Iterable, Iterator
from typing import Any

import pytest

from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.attack import resolve_attack
from golden_harness import ScriptedRngFactory, Strike, Struck, TallyContexts


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--record",
        action="store_true",
        help="measure the feature trials that are not recorded on this code, and "
        "record those that pass (docs/decisions.md § w4j)",
    )


@pytest.fixture
def scripted_rng() -> Iterator[ScriptedRngFactory]:
    """Hands out `ScriptedRng`s, and fails the test if any face is left over."""
    made: list[ScriptedRng] = []

    def make(faces: Iterable[int]) -> ScriptedRng:
        rng = ScriptedRng(faces)
        made.append(rng)
        return rng

    yield make
    for index, rng in enumerate(made):
        if not rng.exhausted:
            pytest.fail(
                f"scripted generator {index} has {rng.remaining} faces left over: "
                "the script and the unit of work disagree"
            )


@pytest.fixture
def strike(scripted_rng: ScriptedRngFactory) -> Strike:
    """`strike(attacker, defender, faces, **resolve_attack_kwargs)`: resolve one
    attack on `faces` and return what it did, damage attributed by source."""

    def resolve(
        attacker: Creature, defender: Creature, faces: Iterable[int], **kwargs: Any
    ) -> Struck:
        contexts = TallyContexts()
        result = resolve_attack(
            attacker, defender, rng=scripted_rng(faces), contexts=contexts, **kwargs
        )
        return Struck(result.outcome, result.damage_dealt, contexts.parts_by_source())

    return resolve
