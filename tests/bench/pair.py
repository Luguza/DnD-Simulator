"""Prices a change on the spike against another checkout of the repository.

    git worktree add ../base origin/<milestone branch>
    uv run python tests/bench/pair.py ../base

Two processes, one per checkout, take turns on their own CPU time, and a fresh
two are launched `LAUNCHES` times. It prints the call counts and whether the two
fought the same fight, then the median ratio over the launches and its
quartiles.

`ROADMAP.md` § Sequencing principles, 10; `docs/decisions.md` § The plan review
after w3r.
"""

import argparse
import cProfile
import pstats
import subprocess
import sys
import time
from collections.abc import Sequence
from importlib import import_module
from pathlib import Path
from statistics import median, quantiles
from typing import Any, Final, NamedTuple

HERE: Final = Path(__file__).resolve().parents[2]
LAUNCHES: Final = 16
PAIRS: Final = 4
"""Per launch."""
ENCOUNTERS: Final = 50
PROFILED: Final = 300


class Profile(NamedTuple):
    """A fixed-seed run's call count, and what it left behind: the attacks it
    resolved, the hero's hit points and the generator's next number."""

    calls: int
    fight: tuple[int, int, int]


class Paired(NamedTuple):
    """One configuration's comparison: `ratios` are this checkout's rate over
    the base's over the launches: lower quartile, median and upper."""

    base: Profile
    here: Profile
    ratios: tuple[float, float, float]


def _serve(root: Path) -> None:
    """The child: answers `profile` and `rate` requests from `root`'s code."""
    sys.path[:0] = [str(root / "src"), str(root / "tests")]
    import dndsim

    if not Path(str(dndsim.__file__)).is_relative_to(root):
        raise SystemExit(f"imported {dndsim.__file__}, which is not {root}'s")
    from dndsim.tools.spike import build_spike, run_encounter

    weapons: dict[str, Any] = {}
    # A checkout from before `w2f2` names its own weapons.
    if (root / "tests" / "weapon_fixtures.py").exists():
        fixtures: Any = import_module("weapon_fixtures")
        weapons = {"greatsword": fixtures.GREATSWORD, "maul": fixtures.MAUL}

    warm = {p: build_spike(1, provoking=p, **weapons) for p in (False, True)}
    for spike, rng in warm.values():
        run_encounter(spike, rng)
    print("ready", flush=True)
    for line in sys.stdin:
        request, provoking, encounters = line.split()
        if request == "profile":
            spike, rng = build_spike(1, provoking=provoking == "1", **weapons)
            profiler = cProfile.Profile()
            profiler.enable()
            resolved = sum(run_encounter(spike, rng) for _ in range(int(encounters)))
            profiler.disable()
            stats: Any = pstats.Stats(profiler)
            print(stats.total_calls, resolved, spike.hero.hp, rng.roll(10**6))
        else:
            spike, rng = warm[provoking == "1"]
            started = time.process_time()
            resolved, elapsed = 0, 0.0
            # Windows advances the CPU clock only every 15.6 ms.
            while not elapsed:
                resolved += sum(
                    run_encounter(spike, rng) for _ in range(int(encounters))
                )
                elapsed = time.process_time() - started
            print(resolved / elapsed)
        sys.stdout.flush()


class _Arm:
    def __init__(self, root: Path) -> None:
        self.process = subprocess.Popen(
            [sys.executable, __file__, "--serve", str(root)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self._read()

    def _read(self) -> str:
        assert self.process.stdout is not None
        line: str = self.process.stdout.readline()
        if not line:
            raise RuntimeError("a checkout's process died; its error is above")
        return line

    def ask(self, request: str, provoking: bool, encounters: int) -> list[str]:
        assert self.process.stdin is not None
        self.process.stdin.write(f"{request} {int(provoking)} {encounters}\n")
        self.process.stdin.flush()
        return self._read().split()

    def profile(self, provoking: bool, encounters: int) -> Profile:
        calls, resolved, hp, following = map(
            int, self.ask("profile", provoking, encounters)
        )
        return Profile(calls, (resolved, hp, following))

    def rate(self, provoking: bool, encounters: int) -> float:
        return float(self.ask("rate", provoking, encounters)[0])

    def close(self) -> None:
        self.process.communicate()


def compare(
    base: Path,
    *,
    provoking: bool,
    launches: int = LAUNCHES,
    pairs: int = PAIRS,
    encounters: int = ENCOUNTERS,
    profiled: int = PROFILED,
) -> Paired:
    """This checkout against the one at `base`, alternating which goes first."""
    profiles: list[Profile] = []
    ratios: list[float] = []
    for launch in range(launches):
        arms = _Arm(base.resolve()), _Arm(HERE)
        try:
            if not launch:
                profiles = [arm.profile(provoking, profiled) for arm in arms]
            paired = []
            for index in range(pairs):
                order = arms if (launch + index) % 2 else arms[::-1]
                rates = {arm: arm.rate(provoking, encounters) for arm in order}
                paired.append(rates[arms[1]] / rates[arms[0]])
            ratios.append(median(paired))
        finally:
            for arm in arms:
                arm.close()
    low, middle, high = quantiles(ratios, n=4)
    return Paired(profiles[0], profiles[1], (low, middle, high))


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("base", type=Path, help="the other checkout's root")
    parser.add_argument("--launches", type=int, default=LAUNCHES)
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.launches < 2:
        parser.error("--launches needs at least 2, to have quartiles")
    if args.serve:
        _serve(args.base)
        return
    for provoking in (False, True):
        result = compare(args.base, provoking=provoking, launches=args.launches)
        base, here = result.base, result.here
        low, middle, high = result.ratios
        print("default" if provoking else "--no-provoking")
        print(f"  calls {base.calls:,} -> {here.calls:,}", end=" ")
        print(f"({here.calls / base.calls - 1:+.1%})")
        same = here.fight == base.fight
        print("  the same fight" if same else f"  {base.fight} -> {here.fight}")
        print(f"  rate {middle:.3f} (quartiles {low:.3f} to {high:.3f})")


if __name__ == "__main__":
    main()
