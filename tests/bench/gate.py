"""The benchmark regression gate's runner (ROADMAP w3i).

`measure_gate()` times the spike and a pure-Python microbenchmark in
alternation, so both sides see the same runner; `verdict()` holds the median
ratio of the two against the one committed in `gate_reference.json`; `witness()`
says whether the spike's fixtures still did their work. Why each is shaped as it
is: `docs/decisions.md` § w3i.
"""

import json
import time
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Final

from dndsim.tools.spike import (
    ATTACKS_PER_TURN,
    ENEMIES,
    ROUNDS_PER_ENCOUNTER,
    Spike,
    build_spike,
    run_encounter,
)
from weapon_fixtures import GREATSWORD, MAUL

REFERENCE: Final = Path(__file__).with_name("gate_reference.json")

TOLERANCE: Final = 0.10
"""The regression the gate fails on (DESIGN.md § The benchmark gate)."""

ENCOUNTERS: Final = 1000
"""A floor, not a default to trim (`docs/decisions.md` § w0i)."""

REPEATS: Final = 5

KERNEL_ROUNDS: Final = 5_000_000
"""Sized so one timed kernel run takes about as long as one timed spike run."""

KERNEL_CHECKSUM: Final = 58_601_639
"""What `kernel(KERNEL_ROUNDS)` returns: the microbenchmark's own witness."""

RESOLUTIONS_PER_ENCOUNTER: Final = ROUNDS_PER_ENCOUNTER * (ATTACKS_PER_TURN + ENEMIES)

MUST_APPLY: Final = (
    "heavy_weapon_rider.rider",  # every hit
    "elemental_weapon.burn",  # every hit
    "brutal_strike.strike",  # once per turn — the ledger let it through
    "poisoned_blade.poison",  # once per own turn
    "divine_smite.smite",  # gated — the APL let it through
    "reckless_attack.reckless",  # gated, on the declare side
    "rage_damage.rage",  # state-dependent
    "frenzy_dice.frenzy",  # state-dependent
    "sneak_attack.sneak",  # once per turn and state-dependent
    "bloodied_bonus.bloodied",  # conditional on the target being Bloodied
    "vex_spender.spend",  # conditional on the roll
    "uncanny_dodge.dodge",  # gated *and* costed — the victim's side
)
"""The spike hero's handlers that apply in a fair fight."""


class _Cell:
    __slots__ = ("count", "total")

    def __init__(self) -> None:
        self.count = 0
        self.total = 0

    def add(self, value: int) -> int:
        self.count += 1
        self.total += value
        return self.total


def kernel(rounds: int) -> int:
    """A fixed amount of interpreter work that imports nothing from `dndsim`:
    method calls on slotted objects, small tuples, dict lookups and integer
    arithmetic. Returns a checksum of it."""
    cells = {key: _Cell() for key in range(16)}
    state = 12345
    checksum = 0
    for _ in range(rounds):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        pair = (state >> 4 & 15, state & 255)
        checksum = (checksum + cells[pair[0]].add(pair[1])) % 1_000_000_007
    return checksum


@dataclass(frozen=True, slots=True)
class GateRun:
    """One measurement: the spike's rate over the kernel's, per repeat."""

    ratios: tuple[float, ...]
    resolutions: int
    checksum: int
    applied: dict[str, int]

    @property
    def ratio(self) -> float:
        return median(self.ratios)

    @property
    def spread(self) -> float:
        """The repeats' range as a fraction of their median."""
        return (max(self.ratios) - min(self.ratios)) / self.ratio


def measure_gate(
    encounters: int = ENCOUNTERS,
    repeats: int = REPEATS,
    kernel_rounds: int = KERNEL_ROUNDS,
) -> GateRun:
    """Times `kernel_rounds` of the kernel, then `encounters` of the spike,
    `repeats` times after a warmup of each. Returns their ratios, the last
    spike run's resolutions, the last kernel run's checksum, and the handlers'
    applications over every encounter fought, the warmup's included."""
    spike, rng = build_spike(0, greatsword=GREATSWORD, maul=MAUL)
    kernel(max(kernel_rounds // 10, 1))
    for _ in range(max(encounters // 10, 1)):
        run_encounter(spike, rng)

    ratios: list[float] = []
    resolutions = checksum = 0
    for _ in range(repeats):
        started = time.perf_counter()
        checksum = kernel(kernel_rounds)
        kernel_rate = kernel_rounds / (time.perf_counter() - started)

        started = time.perf_counter()
        resolutions = sum(run_encounter(spike, rng) for _ in range(encounters))
        spike_rate = resolutions / (time.perf_counter() - started)

        ratios.append(spike_rate / kernel_rate)
    return GateRun(tuple(ratios), resolutions, checksum, applied_counts(spike))


def applied_counts(spike: Spike) -> dict[str, int]:
    """How many times each of the hero's handlers applied, by
    `source_id.handler`."""
    dispatcher = spike.hero.dispatcher
    return {
        f"{bound.source_id}.{bound.handler.name}": bound.applied
        for source in dispatcher.sources()
        for bound in dispatcher._bound[source]
    }


def witness(run: GateRun, encounters: int, kernel_rounds: int) -> list[str]:
    """What the run failed to do that a fair measurement does. Empty when both
    sides did their work."""
    failures = []
    if run.resolutions != encounters * RESOLUTIONS_PER_ENCOUNTER:
        failures.append(
            f"the spike resolved {run.resolutions} attacks in {encounters} "
            f"encounters, not {encounters * RESOLUTIONS_PER_ENCOUNTER}"
        )
    if kernel_rounds == KERNEL_ROUNDS and run.checksum != KERNEL_CHECKSUM:
        failures.append(f"the kernel's checksum is {run.checksum}")
    failures.extend(
        f"{name} never applied" for name in MUST_APPLY if not run.applied.get(name)
    )
    return failures


def reference() -> float:
    """The committed ratio the gate holds a run against."""
    return float(json.loads(REFERENCE.read_text())["ratio"])


def verdict(ratio: float, against: float) -> str | None:
    """Why `ratio` fails the gate against `against`, or None if it passes."""
    floor = against * (1 - TOLERANCE)
    if ratio >= floor:
        return None
    return (
        f"spike/kernel ratio {ratio:.4f} is {1 - ratio / against:.1%} under the "
        f"reference {against:.4f}; the gate fails below {floor:.4f}"
    )
