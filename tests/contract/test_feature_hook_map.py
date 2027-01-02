"""`docs/feature-hook-map.md` against the hook registry and its own gap table.

`docs/decisions.md` § w3e, § w3f.
"""

import ast
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from dndsim.builds.schema import BuildSpec
from dndsim.core.timeline import Reset
from dndsim.features.base import import_features
from dndsim.hooks.registry import Phase, all_hooks

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "docs" / "feature-hook-map.md"

_FEATURE_COLUMNS = 10
_NOT_HOOKS = frozenset({"command", "build", "none"})


def _table(heading: str) -> list[list[str]]:
    """The body rows of every table under `## heading`, as stripped cells."""
    section = MAP.read_text("utf-8").split(f"\n## {heading}\n", 1)[1]
    lines = section.split("\n## ", 1)[0].splitlines()
    rows = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in lines
        if line.startswith("|") and not line.startswith("|---")
    ]
    headings = {"feature_id", "gap"}
    return [row for row in rows if row[0] not in headings]


FEATURES = _table("Features")
GAPS = {row[0]: row for row in _table("Gaps")}


def test_every_row_has_the_schema_and_its_vocabulary() -> None:
    phases = {phase.name.lower() for phase in Phase}
    budgets = {reset.value for reset in Reset} | {"-"}
    for row in FEATURES:
        assert len(row) == _FEATURE_COLUMNS, row
        _, hook, _, phase, _, once_per, confidence = row[:7]
        assert once_per in budgets, row
        assert confidence in {"high", "medium"}, row
        assert (phase == "-") if hook in _NOT_HOOKS else (phase in phases), row


def test_every_hook_is_registered_and_carries_its_own_scope() -> None:
    scopes = {spec.name: spec.scope.value for spec in all_hooks()}
    scopes.update(dict.fromkeys(_NOT_HOOKS, "-"))
    wrong = [row for row in FEATURES if scopes.get(row[1]) != row[2]]
    assert wrong == []


def test_a_rows_gap_kind_is_its_gaps_kinds() -> None:
    for row in FEATURES:
        codes = [] if row[8] == "-" else row[8].split()
        kinds = sorted({GAPS[code][1] for code in codes})
        assert row[7] == ("+".join(kinds) or "-"), row


def test_a_clause_with_no_hook_names_the_gap() -> None:
    assert [row for row in FEATURES if row[1] == "none" and row[8] == "-"] == []


def test_each_gap_counts_the_features_that_name_it() -> None:
    named: defaultdict[str, set[str]] = defaultdict(set)
    for row in FEATURES:
        for code in row[8].split():
            named[code].add(row[0])
    counts = {code: str(len(named[code])) for code in GAPS}
    assert counts == {code: row[2] for code, row in GAPS.items()}


def test_a_gaps_task_names_it_in_its_roadmap_row() -> None:
    roadmap = (ROOT / "ROADMAP.md").read_text("utf-8")
    unnamed = []
    for code, row in GAPS.items():
        if row[3] == "declare":
            continue
        task = row[3].split()[0].strip(",")
        line = next(x for x in roadmap.splitlines() if x.startswith(f"| {task} | "))
        name = rf"{code}\b" if code.startswith("#") else f"`{code}`"
        if not re.search(name, line):
            unnamed.append(f"{code}: not in {task}'s row")
    assert unnamed == []


def test_a_gap_a_w3_task_closes_is_closed() -> None:
    progress = (ROOT / "docs" / "progress.md").read_text("utf-8")
    done = set(re.findall(r"^\| \d+ \| (\w+) — .* \| done \|", progress, re.M))
    waiting = {row[3].split()[0].strip(",") for row in GAPS.values()} - done
    assert {task for task in waiting if task.startswith("w3")} == set()


def _defined() -> Iterator[str]:
    """Every name `src/` defines: classes, functions, fields, enum members and
    parameters."""
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            match node:
                case ast.ClassDef(name=name) | ast.FunctionDef(name=name):
                    yield name
                case ast.AnnAssign(target=ast.Name(id=name)):
                    yield name
                case ast.Assign(targets=[ast.Name(id=name)]):
                    yield name
                case ast.arg(arg=name):
                    yield name


def test_a_closed_gap_names_calls_that_exist_and_an_open_one_none() -> None:
    known = {*_defined(), "True", "False", "isinstance"}
    known.update(spec.name for spec in all_hooks())
    wrong = []
    for code, row in GAPS.items():
        calls = re.findall(r"`([^`]+)`", row[5])
        if bool(calls) is not row[3].startswith("w3"):
            wrong.append(f"{code}: goes to {row[3]} and writes {row[5]!r}")
        for name in re.findall(r"[A-Za-z_]\w*", " ".join(calls)):
            if name not in known:
                wrong.append(f"{code}: {name} does not exist")
    assert wrong == []


def test_every_declared_gap_says_why() -> None:
    declared = {code for code, row in GAPS.items() if row[3] == "declare"}
    reasons = {row[0]: row[1] for row in _table("Declared gaps")}
    assert reasons.keys() == declared
    assert all(reasons.values())


def test_the_opening_counts_the_rows_below_it() -> None:
    mapped = {row[0] for row in FEATURES}
    gapped = {row[0] for row in FEATURES if row[8] != "-"}
    excluded = len(_table("Excluded"))
    opening = " ".join(MAP.read_text("utf-8").split("\n## ", 1)[0].split())
    assert (
        f"covers the {len(mapped) + excluded} class, subclass and optional features"
        in opening
    )
    assert f"{len(mapped)} matter in a fight and have {len(FEATURES)} rows" in opening
    assert f"and {excluded} are excluded" in opening
    assert (
        f"{len(mapped - gapped)} of the {len(mapped)} need nothing that is missing; "
        f"{len(gapped)} have at least one gap" in opening
    )


def test_no_feature_is_both_mapped_and_excluded() -> None:
    excluded = [row[0] for row in _table("Excluded")]
    assert len(excluded) == len(set(excluded))
    assert {row[0] for row in FEATURES}.isdisjoint(excluded)


def test_every_build_choice_says_what_makes_it() -> None:
    """A key of a build, or a row of the queue that is still to come.

    `docs/decisions.md` § The plan review after w4h, Retro.
    """
    roadmap = (ROOT / "ROADMAP.md").read_text("utf-8")
    queue = (ROOT / "docs" / "progress.md").read_text("utf-8")
    checked, unmade = 0, []
    for feature_id, reason in _table("Excluded"):
        if not reason.startswith("build choice"):
            continue
        checked += 1
        maker = reason.removeprefix("build choice: ").strip("`")
        to_come = f"\n| {maker} | " in roadmap and not re.search(
            rf"^\|[^|]*\| {maker} — [^|]*\| done ", queue, re.M
        )
        if maker != "level 19" and maker not in BuildSpec.model_fields and not to_come:
            unmade.append(f"{feature_id}: {reason}")
    assert checked > 20
    assert unmade == []


def test_every_implemented_feature_is_mapped() -> None:
    # Other test modules register features of their own.
    implemented = {
        feature_id
        for feature_id, cls in import_features().items()
        if cls.__module__.startswith("dndsim.")
    }
    assert implemented <= {row[0] for row in FEATURES}
