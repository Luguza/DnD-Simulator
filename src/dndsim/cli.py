"""The `dndsim` command line: a thin Typer adapter over `api.py` (DESIGN.md
§ CLI surface). It parses arguments, calls the API and prints what a reporter
renders; it holds no simulation logic (`docs/decisions.md` § w2h)."""

import difflib
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Annotated, Final, NoReturn

import typer

from dndsim import api
from dndsim.api import DummySpec, LogLevel
from dndsim.core.errors import DndSimError
from dndsim.reporting.render_json import render_json
from dndsim.reporting.render_text import render_inspect, render_text
from dndsim.reporting.render_trace import render_trace

__all__ = ["app", "main"]

app = typer.Typer(
    name="dndsim",
    help="A Monte Carlo D&D 5e (2024) combat simulator.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
)
content = typer.Typer(help="The imported 5etools content.", no_args_is_help=True)
app.add_typer(content, name="content")


class Format(Enum):
    TEXT = "text"
    JSON = "json"


@dataclass(frozen=True, slots=True)
class _Globals:
    seed: int = 0
    log_level: LogLevel = LogLevel.FULL
    jobs: int = 1


_DUMMY_KNOBS: Final = {
    "ac": int,
    "hp": int,
    "count": int,
    "speed_ft": int,
    "save_dc": int,
    "legendary_resistances": int,
    "regeneration": int,
    "name": str,
}
"""The `--dummy` knobs written as `key=value`: the scalar ones of `DummySpec`."""

BuildArg = Annotated[Path, typer.Argument(help="A build file.", metavar="BUILD")]
DummyOpt = Annotated[
    list[str] | None,
    typer.Option(help="Dummy knobs as key=value, e.g. ac=16,hp=60."),
]
_BENCH_BUILD: Final = Path("builds/fighter_gwm_l5.yaml")
"""The build `bench` measures the runner on unless told another."""

SeedOpt = Annotated[
    int | None, typer.Option("--seed", help="Overrides the global --seed.")
]


def _fail(message: str) -> NoReturn:
    typer.echo(f"dndsim: {message}", err=True)
    raise typer.Exit(1)


@contextmanager
def _refusals() -> Iterator[None]:
    """What the API refuses, as a one-line message and exit code 1."""
    try:
        yield
    except (DndSimError, ValueError, OSError) as error:
        _fail(str(error))


def _globals(ctx: typer.Context) -> _Globals:
    found = ctx.find_object(_Globals)
    return _Globals() if found is None else found


def _dummy(written: list[str] | None) -> DummySpec:
    knobs: dict[str, object] = {}
    parts = (part for text in written or () for part in text.split(","))
    for item in (part for part in parts if part):
        key, sep, value = item.partition("=")
        key = key.strip()
        if not sep or key not in _DUMMY_KNOBS:
            close = difflib.get_close_matches(key, _DUMMY_KNOBS, n=1)
            hint = f"; did you mean {close[0]!r}?" if close else ""
            raise typer.BadParameter(
                f"{item!r} is not key=value with a key of {sorted(_DUMMY_KNOBS)}{hint}",
                param_hint="--dummy",
            )
        try:
            knobs[key] = _DUMMY_KNOBS[key](value.strip())
        except ValueError:
            raise typer.BadParameter(
                f"{key} is a whole number, not {value!r}", param_hint="--dummy"
            ) from None
    try:
        return DummySpec(**knobs)  # type: ignore[arg-type]
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="--dummy") from None


def _emit(text: str, output: Path | None) -> None:
    if output is None:
        sys.stdout.write(text)
    else:
        output.write_text(text, encoding="utf-8")


@app.callback()
def _main(
    ctx: typer.Context,
    seed: Annotated[int, typer.Option(help="The master seed.")] = 0,
    log_level: Annotated[
        LogLevel, typer.Option(help="How much of the event log is kept.")
    ] = LogLevel.FULL,
    jobs: Annotated[int, typer.Option(help="Worker processes.")] = 1,
) -> None:
    ctx.obj = _Globals(seed, log_level, jobs)


@app.command()
def sim(
    ctx: typer.Context,
    build: BuildArg,
    dummy: DummyOpt = None,
    iterations: Annotated[int, typer.Option("-n", "--iterations")] = 1000,
    format: Annotated[Format, typer.Option("--format")] = Format.TEXT,
    output: Annotated[Path | None, typer.Option("-o", "--output")] = None,
    seed: SeedOpt = None,
    jobs: Annotated[
        int | None, typer.Option(help="Overrides the global --jobs.")
    ] = None,
) -> None:
    """Simulate BUILD against target dummies and report its damage."""
    settings = _globals(ctx)
    with _refusals():
        catalogue = api.load_catalogue()
        result = api.run_sim(
            api.SimConfig(
                builds=(api.read_build(build),),
                catalogue=catalogue,
                dummy=_dummy(dummy),
                iterations=iterations,
                seed=settings.seed if seed is None else seed,
                jobs=settings.jobs if jobs is None else jobs,
            )
        )
    document = render_json(result) + "\n"
    _emit(render_text(document) if format is Format.TEXT else document, output)


@app.command()
def trace(
    ctx: typer.Context,
    build: BuildArg,
    dummy: DummyOpt = None,
    seed: SeedOpt = None,
    log_level: Annotated[
        LogLevel | None, typer.Option(help="Overrides the global --log-level.")
    ] = None,
) -> None:
    """Replay one fight of BUILD, blow by blow, seeded from --seed."""
    settings = _globals(ctx)
    with _refusals():
        traced = api.run_trace(
            api.SimConfig(
                builds=(api.read_build(build),),
                catalogue=api.load_catalogue(),
                dummy=_dummy(dummy),
            ),
            settings.seed if seed is None else seed,
            settings.log_level if log_level is None else log_level,
        )
    sys.stdout.write(render_trace(traced.records, traced.result))


@app.command()
def inspect(build: BuildArg) -> None:
    """Show the character BUILD resolves to, and its policy as parsed."""
    with _refusals():
        report = api.inspect_build(api.read_build(build), api.load_catalogue())
    sys.stdout.write(render_inspect(report))


@app.command()
def validate(build: BuildArg) -> None:
    """Check BUILD against the content and its policy, without simulating.
    Exits non-zero on what it refuses."""
    with _refusals():
        api.validate_build(api.read_build(build), api.load_catalogue())
    typer.echo(f"{build}: ok")


@app.command()
def check(
    packet: Annotated[
        Path | None,
        typer.Option(help="A task packet, whose allowlist the diff is held to."),
    ] = None,
    base: Annotated[
        str | None,
        typer.Option(help="The branch the batch left, for --packet."),
    ] = None,
) -> None:
    """Hold the authored content to the feature linter and the no-op detector,
    and list what it declares it cannot express. Exits non-zero on a finding."""
    with _refusals():
        report = api.run_check(packet, base)
    for gap in report.gaps:
        typer.echo(gap)
    for finding in report.findings:
        typer.echo(str(finding), err=True)
    typer.echo(f"{len(report.gaps)} declared gaps, {len(report.findings)} findings")
    if report.findings:
        raise typer.Exit(1)


@app.command()
def bench(
    ctx: typer.Context,
    encounters: Annotated[int, typer.Option(help="Encounters per repeat.")] = 1000,
    repeats: Annotated[int, typer.Option(help="Repeats; the median is kept.")] = 5,
    seed: SeedOpt = None,
    build: Annotated[
        Path | None,
        typer.Option(
            help="The build the runner is measured on, against the default "
            "dummy; default builds/fighter_gwm_l5.yaml."
        ),
    ] = None,
    runner: Annotated[
        bool, typer.Option(help="Also measure the runner beside the spike.")
    ] = True,
) -> None:
    """Measure attack resolutions per second per core against the budget, and
    the runner's beside it. Exits non-zero when the budget is missed."""
    settings = _globals(ctx)
    with _refusals():
        spec = (
            api.read_build(_BENCH_BUILD if build is None else build) if runner else None
        )
        result = api.run_bench(
            api.load_catalogue(),
            encounters,
            repeats,
            settings.seed if seed is None else seed,
            spec,
        )
    if result.runner is not None:
        typer.echo(
            f"runner: {result.runner.rate:,.0f} attack resolutions/sec/core, "
            f"{result.runner.encounters:,.0f} encounters/sec/core"
        )
    verdict = "PASS" if result.passed else "MISS"
    typer.echo(
        f"{result.rate:,.0f} attack resolutions/sec/core "
        f"(budget {result.budget:,}): {verdict}"
    )
    if not result.passed:
        raise typer.Exit(1)


@content.command("fetch")
def fetch(
    sha: Annotated[
        str | None,
        typer.Argument(help="The upstream commit; default the pinned one."),
    ] = None,
) -> None:
    """Download the 5etools data at one pinned commit into data/."""
    with _refusals():
        pinned = api.fetch_content(sha)
    typer.echo(f"fetched 5etools at {pinned}")


def main() -> None:
    """The console script."""
    app()


if __name__ == "__main__":
    main()
