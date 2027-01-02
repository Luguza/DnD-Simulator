"""The public surface: running, tracing, inspecting and validating a build, the
benchmark, the feature linter and the content fetch (DESIGN.md § Interfaces:
library, CLI, and files; `docs/decisions.md` § w2g, § w2h, § w3b)."""

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import Any, NamedTuple

from dndsim import __version__
from dndsim.apl.apl import Apl
from dndsim.apl.reachability import unreachable
from dndsim.builds.loader import Catalogue, load_build, parse_build
from dndsim.builds.schema import BuildSpec
from dndsim.content.fetch import fetch
from dndsim.content.loader import DEFAULT_DATA_DIR, ContentError, Dataset
from dndsim.core.geometry import Cell
from dndsim.core.log import LogLevel, Record
from dndsim.creatures.dummy import DummySpec
from dndsim.engine.encounter import DEFAULT_MAX_ROUNDS
from dndsim.reporting.result import (
    BuildProvenance,
    Provenance,
    SeedResult,
    SimResult,
    aggregate,
)
from dndsim.sim.runner import iteration_seeds, run
from dndsim.sim.scenario import PARTY, Scenario, build_hash, load
from dndsim.tools.check_features import CheckReport, check
from dndsim.tools.spike import BUDGET_PER_SECOND, measure

__all__ = [
    "Bench",
    "CheckReport",
    "DummySpec",
    "RunnerBench",
    "LogLevel",
    "SeedResult",
    "SimConfig",
    "SimResult",
    "Trace",
    "fetch_content",
    "inspect_build",
    "load_catalogue",
    "read_build",
    "run_bench",
    "run_check",
    "run_sim",
    "run_trace",
    "validate_build",
]


@dataclass(frozen=True, slots=True)
class SimConfig:
    """What to simulate and how often.

    `builds` fight `dummy`'s dummies, their names checked against
    `catalogue`. The run is `iterations` iterations seeded from master `seed`,
    or, when `seeds` is given, one iteration per seed in that order, each
    seeded from it directly — the same list given twice pairs the two runs
    seed by seed. `apl` replaces a creature's policy by its name, a build's
    or a dummy's. `surprised` names the creatures surprised at the start.
    `jobs` is how many worker processes run the iterations; it changes no
    result.
    """

    builds: Sequence[BuildSpec]
    catalogue: Catalogue
    dummy: DummySpec = DummySpec()
    iterations: int = 1000
    seed: int = 0
    seeds: Sequence[int] | None = None
    apl: Mapping[str, Apl] = field(default_factory=dict)
    surprised: frozenset[str] = frozenset()
    max_rounds: int = DEFAULT_MAX_ROUNDS
    jobs: int = 1


def run_sim(config: SimConfig) -> SimResult:
    """Run `config` and return its result, per seed and summarised.

    Raises `ValueError` for fewer than one iteration or an empty seed list,
    and what `Scenario` and the build loader raise for what they refuse."""
    scenario = _scenario(config)
    if config.seeds is None:
        if config.iterations < 1:
            raise ValueError(
                f"a run has at least one iteration, not {config.iterations}"
            )
        seeds = iteration_seeds(config.seed, config.iterations)
    else:
        if not config.seeds:
            raise ValueError("a seed list has at least one seed")
        seeds = tuple(config.seeds)
    loaded = load(scenario)
    provenance = Provenance(
        engine_version=__version__,
        content_version=config.catalogue.version,
        builds=tuple(
            BuildProvenance(
                name=build.spec.name,
                build_hash=build_hash(build.spec),
                apl_hash=build.apl.canonical_hash,
            )
            for build in loaded.builds
        ),
        scenario=scenario.knobs(),
        seed=None if config.seeds is not None else config.seed,
    )
    iterations = run(scenario, seeds, jobs=config.jobs)
    return aggregate(
        provenance, [iteration.result for iteration in iterations], side=PARTY
    )


def _scenario(config: SimConfig) -> Scenario:
    return Scenario(
        builds=tuple(config.builds),
        catalogue=config.catalogue,
        dummy=config.dummy,
        apl=tuple((name, apl.entries) for name, apl in config.apl.items()),
        surprised=frozenset(config.surprised),
        max_rounds=config.max_rounds,
    )


class Trace(NamedTuple):
    """One fight: its result and every record its log kept."""

    result: SeedResult
    records: tuple[Record, ...]


def run_trace(
    config: SimConfig, seed: int, log_level: LogLevel = LogLevel.FULL
) -> Trace:
    """Fight `config`'s scenario once on a generator seeded from `seed`,
    keeping its log at `log_level`. `config`'s iterations, seeds and jobs are
    not read. Raises what `run_sim` raises for the scenario."""
    (iteration,) = run(_scenario(config), (seed,), log_level=log_level)
    assert iteration.log is not None, "a run asked for a log keeps one"
    return Trace(iteration.result, iteration.log)


def load_catalogue(data: Path = DEFAULT_DATA_DIR) -> Catalogue:
    """Every table imported from the fetched content at `data`. Raises
    `ContentError` when there is none."""
    return Catalogue.from_dataset(Dataset(data))


def fetch_content(sha: str | None = None, data: Path = DEFAULT_DATA_DIR) -> str:
    """Fetch the content at commit `sha` (default: the pinned one) into `data`
    and return the SHA. Raises `ContentError` for a SHA that is not one."""
    return fetch(data, sha)


def read_build(path: Path) -> BuildSpec:
    """The build file at `path`, shape-checked. Raises `BuildError`."""
    return parse_build(path.read_text(encoding="utf-8"))


def validate_build(spec: BuildSpec, catalogue: Catalogue) -> None:
    """Load `spec` against `catalogue` without simulating it. Raises
    `BuildError`, or `AplLoadError` for its policy."""
    load_build(spec, catalogue)


def inspect_build(spec: BuildSpec, catalogue: Catalogue) -> dict[str, Any]:
    """The character `spec` builds against `catalogue`, as JSON values: what it
    is built from, its numbers, what it carries, every source attached and
    every resource with its recovery, and its policy as parsed, with the
    entries that can never fire. Raises what `validate_build` raises."""
    build = load_build(spec, catalogue)
    character = build.character(Cell(0, 0))
    stats = character.stats
    return {
        "name": character.name,
        "class": character.character_class.name,
        "subclass": character.subclass,
        "level": stats.level,
        "species": character.species.name,
        "background": character.background.name,
        "feats": list(character.feats),
        "abilities": {
            ability.name.lower(): {
                "score": score,
                "modifier": character.modifier(ability),
            }
            for ability, score in stats.abilities.items()
        },
        "proficiency_bonus": stats.proficiency_bonus,
        "saving_throws": sorted(a.name.lower() for a in stats.saving_throws),
        "skills": sorted(stats.skills),
        "expertise": sorted(stats.expertise),
        "max_hp": character.max_hp,
        "armour_class": character.armour_class,
        "speed_ft": character.speed_ft,
        "size": character.size.value,
        "armour": character.armour.name,
        "shield": character.shield,
        "held": [weapon.name for weapon in character.held],
        "stowed": {weapon.name: n for weapon, n in character.stowed.items()},
        "sources": [source.ID for source in character.dispatcher.sources()],
        "resources": [
            {
                "key": pool.key,
                "label": pool.spec.label,
                "maximum": pool.maximum,
                "recovery": [
                    {"trigger": r.trigger.name.lower(), "amount": r.amount}
                    for r in pool.spec.recovery
                ],
            }
            for pool in character.resources
        ],
        "apl": {
            "hash": build.apl.canonical_hash,
            "entries": [entry.to_mapping() for entry in build.apl.entries],
            "unreachable": [
                {"entry": dead.entry, "reason": dead.reason}
                for dead in unreachable(build.apl)
            ],
        },
    }


class RunnerBench(NamedTuple):
    """The runner's side of a benchmark: the party's attack resolutions a
    second, the encounters a second, and the resolutions in one repeat."""

    rate: float
    encounters: float
    resolutions: int


class Bench(NamedTuple):
    """One benchmark: the spike's measured rate, its resolutions in one
    repeat, the budget it is checked against, and the runner's measurement
    when one was asked for."""

    rate: float
    resolutions: int
    budget: int
    runner: RunnerBench | None = None

    @property
    def passed(self) -> bool:
        return self.rate >= self.budget


def run_bench(
    catalogue: Catalogue,
    encounters: int = 1000,
    repeats: int = 5,
    seed: int = 0,
    build: BuildSpec | None = None,
) -> Bench:
    """`measure()` with `provoking=False` and `catalogue`'s Greatsword and
    Maul, checked against `BUDGET_PER_SECOND` (`docs/decisions.md` § w2h).
    With `build`, also `run_sim()` of `build` against the default dummy on
    seeds `seed` to `seed + encounters - 1`, one process, median of `repeats`
    after a warm-up (`docs/decisions.md` § w3n). Raises `KeyError` when the
    catalogue holds neither weapon, and what `run_sim()` raises."""
    rate, resolutions = measure(
        encounters,
        repeats,
        seed,
        greatsword=catalogue.weapons["Greatsword"],
        maul=catalogue.weapons["Maul"],
        provoking=False,
    )
    runner = (
        None
        if build is None
        else _bench_runner(catalogue, build, encounters, repeats, seed)
    )
    return Bench(rate, resolutions, BUDGET_PER_SECOND, runner)


def _bench_runner(
    catalogue: Catalogue, build: BuildSpec, encounters: int, repeats: int, seed: int
) -> RunnerBench:
    def config(count: int) -> SimConfig:
        return SimConfig(
            builds=(build,),
            catalogue=catalogue,
            seeds=range(seed, seed + count),
        )

    run_sim(config(max(encounters // 10, 1)))
    timed = config(encounters)
    rates: list[float] = []
    per_encounter: list[float] = []
    resolutions = 0
    for _ in range(repeats):
        started = time.perf_counter()
        result = run_sim(timed)
        elapsed = time.perf_counter() - started
        resolutions = sum(
            sum(seed_result.attacks_per_round) for seed_result in result.per_seed
        )
        rates.append(resolutions / elapsed)
        per_encounter.append(encounters / elapsed)
    return RunnerBench(median(rates), median(per_encounter), resolutions)


def run_check(packet: Path | None = None, base: str | None = None) -> CheckReport:
    """`check()` of the checkout this package runs from. Raises `ContentError`
    outside one, and `PacketError` for a `packet` and `base` it refuses."""
    root = Path(__file__).resolve().parents[2]
    if not (root / "tests" / "golden").is_dir():
        raise ContentError(
            f"{root} is no checkout of this repository, and `check` reads its "
            "sources and its goldens; run it from one, with `uv run`"
        )
    return check(root, packet=packet, base=base)
