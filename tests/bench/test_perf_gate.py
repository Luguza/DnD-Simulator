"""The w3i contract: a deliberate slowdown fails the gate and a rerun does not.

The timed tests are marked `bench`; the CI job runs them tracked but
non-blocking (`docs/decisions.md` § w3i).
"""

import time

import pytest
from perf_gate import (
    ENCOUNTER_FLOOR,
    REFERENCE_RATIO,
    TOLERANCE,
    WITNESSES,
    idle,
    measure,
    verdict,
)

from dndsim.core.rng import Rng
from dndsim.tools.spike import Spike, build_spike, run_encounter
from weapon_fixtures import GREATSWORD, MAUL

_SLOWDOWN = 0.25
"""Comfortably past `TOLERANCE`, so the test asks whether the gate resolves a
regression, not whether it resolves one at the edge."""


def _slowed(spike: Spike, rng: Rng) -> int:
    """One encounter, then a busy-wait of `_SLOWDOWN` of its own duration."""
    started = time.perf_counter()
    resolutions = run_encounter(spike, rng)
    until = time.perf_counter() + _SLOWDOWN * (time.perf_counter() - started)
    while time.perf_counter() < until:
        pass
    return resolutions


def test_the_verdict_fails_only_past_the_tolerance() -> None:
    assert verdict(1.0, reference=1.0)
    assert verdict(1.0 - TOLERANCE, reference=1.0)
    assert not verdict(1.0 - TOLERANCE - 0.001, reference=1.0)
    assert verdict(1.5, reference=1.0)


def test_a_timed_run_under_the_floor_is_refused() -> None:
    with pytest.raises(ValueError, match="floor"):
        measure(encounters=ENCOUNTER_FLOOR - 1)


def test_a_spike_that_never_fought_has_every_witness_idle() -> None:
    spike, _ = build_spike(0, greatsword=GREATSWORD, maul=MAUL)

    assert idle(spike) == WITNESSES


def test_a_spike_that_fought_has_no_witness_idle() -> None:
    spike, rng = build_spike(0, greatsword=GREATSWORD, maul=MAUL)
    for _ in range(10):
        run_encounter(spike, rng)

    assert idle(spike) == ()


@pytest.mark.bench
def test_a_rerun_on_unchanged_code_does_not_fail() -> None:
    for _ in range(2):
        measured = measure()

        assert measured.idle == ()
        assert verdict(measured.ratio), (
            f"ratio {measured.ratio:.3f} against a reference of "
            f"{REFERENCE_RATIO:.3f}: more than {TOLERANCE:.0%} slower"
        )


@pytest.mark.bench
def test_a_deliberate_slowdown_fails() -> None:
    measured = measure(encounter=_slowed)

    assert measured.idle == ()
    assert not verdict(measured.ratio), (
        f"a {_SLOWDOWN:.0%} slowdown measured {measured.ratio:.3f} against a "
        f"reference of {REFERENCE_RATIO:.3f} and passed"
    )
