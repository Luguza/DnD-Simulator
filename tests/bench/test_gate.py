"""The benchmark regression gate (ROADMAP w3i).

The two `bench` tests are the gate and its proof that it can fire. The others
check the runner's parts on a run too short to time, and stay in the default
suite. `docs/decisions.md` § w3i.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from unittest.mock import patch

import pytest
from gate import (
    KERNEL_CHECKSUM,
    KERNEL_ROUNDS,
    MUST_APPLY,
    GateRun,
    kernel,
    measure_gate,
    reference,
    verdict,
    witness,
)

from dndsim.engine.attack import AttackResult, resolve_attack


@contextmanager
def _slowed(kernel_rounds_per_attack: int) -> Iterator[None]:
    """Every turn attack the spike makes also runs the kernel."""

    def slow_attack(*args: Any, **kwargs: Any) -> AttackResult:
        kernel(kernel_rounds_per_attack)
        return resolve_attack(*args, **kwargs)

    with patch("dndsim.tools.spike.resolve_attack", slow_attack):
        yield


def _report(run: GateRun, against: float) -> str:
    return (
        f"spike/kernel {run.ratio:.5f} against {against:.5f} "
        f"({run.ratio / against - 1:+.1%}), spread {run.spread:.1%} "
        f"over {len(run.ratios)} repeats"
    )


# --- the gate ----------------------------------------------------------------


@pytest.mark.bench
def test_the_spike_holds_its_ratio_to_the_kernel() -> None:
    run = measure_gate()
    against = reference()
    line = _report(run, against)
    print(line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as out:
            out.write(f"Benchmark gate: {line}\n")

    assert witness(run, 1000, KERNEL_ROUNDS) == []
    failure = verdict(run.ratio, against)
    assert failure is None, f"{failure}. {line}"


@pytest.mark.bench
def test_a_deliberate_slowdown_fails_the_gate() -> None:
    """Half an attack's worth of kernel on every turn attack, sized from an
    unslowed run on the same machine and judged against that run, so the gate
    sees a third off the rate while the witness still passes."""
    unslowed = measure_gate(repeats=3)
    with _slowed(round(0.5 / unslowed.ratio)):
        slowed = measure_gate(repeats=3)

    assert witness(slowed, 1000, KERNEL_ROUNDS) == []
    assert verdict(slowed.ratio, unslowed.ratio) is not None, _report(
        slowed, unslowed.ratio
    )


# --- the runner's parts -------------------------------------------------------


def test_the_kernel_checksum_is_the_one_recorded() -> None:
    assert kernel(KERNEL_ROUNDS) == KERNEL_CHECKSUM


def test_a_short_run_does_its_work_on_both_sides() -> None:
    run = measure_gate(encounters=20, repeats=2, kernel_rounds=1000)

    assert len(run.ratios) == 2
    assert run.ratio > 0
    assert witness(run, 20, 1000) == []


def test_the_witness_names_a_rider_that_stopped_applying() -> None:
    run = measure_gate(encounters=20, repeats=1, kernel_rounds=1000)
    broken = GateRun(
        run.ratios,
        run.resolutions,
        run.checksum,
        run.applied | {"divine_smite.smite": 0},
    )

    assert witness(broken, 20, 1000) == ["divine_smite.smite never applied"]


def test_the_witness_counts_the_resolutions() -> None:
    run = measure_gate(encounters=20, repeats=1, kernel_rounds=1000)

    assert witness(run, 21, 1000) == [
        "the spike resolved 600 attacks in 21 encounters, not 630"
    ]


def test_every_rider_the_witness_watches_is_on_the_hero() -> None:
    run = measure_gate(encounters=1, repeats=1, kernel_rounds=1)

    assert set(MUST_APPLY) <= set(run.applied)


@pytest.mark.parametrize(
    ("ratio", "fails"), [(1.0, False), (0.9, False), (0.899, True), (1.5, False)]
)
def test_the_gate_fails_only_past_ten_percent_under(ratio: float, fails: bool) -> None:
    assert (verdict(ratio, 1.0) is not None) is fails


def test_the_reference_is_a_positive_ratio() -> None:
    assert reference() > 0
