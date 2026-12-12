"""The CI benchmark gate (ROADMAP w3i): the spike's rate over a same-run baseline.

Each sample times a fixed pure-Python kernel and then a thousand spike
encounters, back to back; the gate reads the median of their ratios against
`REFERENCE_RATIO` and fails below `1 - TOLERANCE` of it. After timing it asserts
the spike's riders still applied, off each handler's `applied` counter.

`docs/decisions.md` § w3i has the reasoning; DESIGN.md § The benchmark gate the
contract. Re-record the reference with
`PYTHONPATH=tests uv run python -m bench.perf_gate`.
"""

import argparse
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Final

from dndsim.core.rng import Rng
from dndsim.tools.spike import Spike, build_spike, run_encounter
from weapon_fixtures import GREATSWORD, MAUL

REFERENCE_RATIO: Final = 1.83
"""Spike resolutions per thousand kernel loops, median over samples; re-recorded
deliberately, never to make a red gate green (`docs/decisions.md` § w3i)."""

TOLERANCE: Final = 0.10
"""The regression DESIGN.md § The benchmark gate fails on."""

ENCOUNTER_FLOOR: Final = 1_000
"""Encounters per timed spike run, a floor (`docs/decisions.md` § w0i)."""

SAMPLES: Final = 5
KERNEL_LOOPS: Final = 2_000_000

WITNESSES: Final = (
    "heavy_weapon_rider.rider",
    "elemental_weapon.burn",
    "brutal_strike.strike",
    "poisoned_blade.poison",
    "divine_smite.smite",
    "reckless_attack.reckless",
    "rage_damage.rage",
    "frenzy_dice.frenzy",
    "sneak_attack.sneak",
    "bloodied_bonus.bloodied",
    "vex_spender.spend",
    "uncanny_dodge.dodge",
)
"""The handlers that must have applied in a timed run, by `source.handler`."""


class _Point:
    __slots__ = ("x", "y")

    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


def _step(point: _Point, table: dict[int, int], i: int) -> int:
    moved = _Point(point.x + 1, point.y - 1)
    return table.get(i & 63, 0) + moved.x - moved.y


def kernel(loops: int = KERNEL_LOOPS) -> int:
    """The baseline: calls, slotted construction, dict reads. Returns `loops`."""
    table = {i: i * 3 for i in range(64)}
    point = _Point(0, 0)
    for i in range(loops):
        _step(point, table, i)
    return loops


@dataclass(frozen=True)
class Sample:
    """One back-to-back pair: kernel loops/sec and spike resolutions/sec."""

    kernel_rate: float
    spike_rate: float

    @property
    def ratio(self) -> float:
        return 1_000 * self.spike_rate / self.kernel_rate


@dataclass(frozen=True)
class Measurement:
    """What a gate run measured and whether its fixtures did their work."""

    samples: tuple[Sample, ...]
    idle: tuple[str, ...]

    @property
    def ratio(self) -> float:
        return median(sample.ratio for sample in self.samples)


def _timed(work: Callable[[], int]) -> float:
    started = time.perf_counter()
    done = work()
    return done / (time.perf_counter() - started)


def _burn(
    spike: Spike, rng: Rng, encounters: int, run: Callable[[Spike, Rng], int]
) -> int:
    return sum(run(spike, rng) for _ in range(encounters))


def idle(spike: Spike) -> tuple[str, ...]:
    """The `WITNESSES` whose `applied` counter on the hero is still zero."""
    dispatcher = spike.hero.dispatcher
    applied = {
        f"{bound.source_id}.{bound.handler.name}": bound.applied
        for source in dispatcher.sources()
        for bound in dispatcher._bound[source]
    }
    return tuple(name for name in WITNESSES if applied.get(name, 0) == 0)


def measure(
    samples: int = SAMPLES,
    encounters: int = ENCOUNTER_FLOOR,
    *,
    encounter: Callable[[Spike, Rng], int] = run_encounter,
) -> Measurement:
    """`samples` back-to-back pairs after one warmup of each side.

    `encounter` replaces one spike encounter, for a test that slows it.
    """
    if encounters < ENCOUNTER_FLOOR:
        raise ValueError(
            f"{encounters} encounters per timed run is under the floor of "
            f"{ENCOUNTER_FLOOR} (docs/decisions.md § w0i)"
        )
    spike, rng = build_spike(0, greatsword=GREATSWORD, maul=MAUL)
    kernel(KERNEL_LOOPS // 10)
    _burn(spike, rng, encounters // 10, encounter)

    taken = tuple(
        Sample(
            kernel_rate=_timed(kernel),
            spike_rate=_timed(lambda: _burn(spike, rng, encounters, encounter)),
        )
        for _ in range(samples)
    )
    return Measurement(taken, idle(spike))


def verdict(ratio: float, reference: float = REFERENCE_RATIO) -> bool:
    """True when `ratio` is within `TOLERANCE` below `reference`, or above it."""
    return ratio >= reference * (1 - TOLERANCE)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Measure the benchmark gate's ratio (ROADMAP w3i)."
    )
    parser.add_argument("--samples", type=int, default=SAMPLES)
    args = parser.parse_args(argv)
    measured = measure(args.samples)
    for sample in measured.samples:
        print(
            f"kernel {sample.kernel_rate:,.0f}/s  spike {sample.spike_rate:,.0f}/s  "
            f"ratio {sample.ratio:.3f}"
        )
    print(f"median ratio {measured.ratio:.3f} (reference {REFERENCE_RATIO:.3f})")
    if measured.idle:
        print(f"idle witnesses: {', '.join(measured.idle)}")
    return 0 if verdict(measured.ratio) and not measured.idle else 1


if __name__ == "__main__":
    raise SystemExit(main())
