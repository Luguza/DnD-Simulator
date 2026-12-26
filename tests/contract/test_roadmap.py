"""ROADMAP.md's Depends columns against its wave graph.

`docs/decisions.md` § The W2 late-wave review, Retro.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROADMAP = ROOT / "ROADMAP.md"

_COUNTS = (
    ("ROADMAP.md", r"^(\d+) tasks across"),
    ("DESIGN.md", r"^(\d+) tasks, their dependency edges"),
    ("CLAUDE.md", r"has (\d+) tasks across"),
)
_TOTALS = ("ROADMAP.md", "DESIGN.md")

_TASK_ID = re.compile(r"\bw\d[a-z]+\d*\b")
_SOLID = re.compile(r"\b([WM]\d)\s*-->\s*")
_DASHED = re.compile(r'\b(W\d)\s*-\.->\|"(w\d[a-z]+\d*) only"\|\s*(W\d)\b')


def _rows(text: str) -> dict[str, list[str]]:
    """Every task id in a task table, with its row's cells after the id."""
    rows: dict[str, list[str]] = {}
    in_table = False
    for line in text.splitlines():
        if line.startswith("| ID | Task | Mode | Depends |"):
            in_table = True
            continue
        if not line.startswith("|"):
            in_table = False
            continue
        cells = [cell.strip() for cell in line.split("|")[1:-1]]
        if in_table and len(cells) >= 4 and _TASK_ID.fullmatch(cells[0]):
            rows[cells[0]] = cells[1:]
    return rows


def _tasks(text: str) -> dict[str, tuple[str, ...]]:
    """Every task id in a task table, with the ids its Depends cell names."""
    return {
        task: tuple(_TASK_ID.findall(cells[2])) for task, cells in _rows(text).items()
    }


def _graph(text: str) -> tuple[set[tuple[str, str]], set[tuple[str, str, str]]]:
    """The mermaid chart's solid edges, and its dashed ones as (from, task, to)."""
    chart = text.split("```mermaid", 1)[1].split("```", 1)[0]
    solid: set[tuple[str, str]] = set()
    for line in chart.splitlines():
        if "-.->" in line:
            continue
        nodes = re.findall(r"\b[WM]\d\b", line)
        if _SOLID.search(line):
            solid.update(zip(nodes, nodes[1:], strict=False))
    return solid, set(_DASHED.findall(chart))


def _reaches(solid: set[tuple[str, str]], start: str, end: str) -> bool:
    seen, frontier = {start}, [start]
    while frontier:
        node = frontier.pop()
        for a, b in solid:
            if a == node and b not in seen:
                seen.add(b)
                frontier.append(b)
    return end in seen


def test_every_dependency_is_a_task() -> None:
    tasks = _tasks(ROADMAP.read_text(encoding="utf-8"))
    assert len(tasks) > 70
    unknown = {
        (task, dep) for task, deps in tasks.items() for dep in deps if dep not in tasks
    }
    assert not unknown


def test_every_cross_wave_edge_is_drawn() -> None:
    text = ROADMAP.read_text(encoding="utf-8")
    solid, dashed = _graph(text)
    undrawn = []
    for task, deps in _tasks(text).items():
        to = f"W{task[1]}"
        for dep in deps:
            frm = f"W{dep[1]}"
            if frm == to or _reaches(solid, frm, to):
                continue
            if (frm, task, to) not in dashed:
                undrawn.append(f"{task} depends on {dep}: no {frm} -> {to} edge")
    assert not undrawn


def test_every_stated_task_count_is_the_tables() -> None:
    count = len(_tasks(ROADMAP.read_text(encoding="utf-8")))
    stated = {
        name: int(m.group(1))
        for name, pattern in _COUNTS
        if (m := re.search(pattern, (ROOT / name).read_text(encoding="utf-8"), re.M))
    }
    assert stated == dict.fromkeys(stated, count)
    assert len(stated) == len(_COUNTS)


def test_every_stated_day_total_is_the_graphs() -> None:
    text = ROADMAP.read_text(encoding="utf-8")
    chart = text.split("```mermaid", 1)[1].split("```", 1)[0]
    total = sum(int(days) for days in re.findall(r"~(\d+) nominal days", chart))
    stated = [
        int(m.group(1))
        for name in _TOTALS
        for m in re.finditer(
            r"Roughly (\d+)\s+nominal", (ROOT / name).read_text(encoding="utf-8")
        )
    ]
    assert stated == [total] * len(_TOTALS)


_PATH = re.compile(r"`([\w./]+\.(?:py|md|ya?ml)|\w+/)`")


def test_every_debt_rows_files_are_in_its_owners_row() -> None:
    """A debt row names no file the row of the task that retires it omits.

    The retiring task is the first one the owner cell names: "`w3f`, via
    `w3e`" is retired by `w3f`.

    `docs/decisions.md` § The M1 / W2 milestone review, Retro.
    """
    text = ROADMAP.read_text(encoding="utf-8")
    rows = _rows(text)
    register = text.split("## The W0 debt register", 1)[1].split("\n## ", 1)[0]
    checked, missing = 0, []
    for line in register.splitlines():
        cells = [cell.strip() for cell in line.split("|")[1:-1]]
        if len(cells) < 4 or not cells[0].isdigit():
            continue
        owner = re.match(r"`(w\d[a-z]+\d*)`", cells[3])
        if owner is None:
            continue
        checked += 1
        row = " ".join(rows[owner.group(1)])
        for path in _PATH.findall(cells[2]):
            if path not in row:
                missing.append(f"#{cells[0]}: {path} not in {owner.group(1)}'s row")
    assert checked > 5
    assert not missing


_UNITS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
]
_TENS = {"ten": 10, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}


def test_the_registers_tally_is_its_tables() -> None:
    """`docs/decisions.md` § The plan review after w3r."""
    text = ROADMAP.read_text(encoding="utf-8")
    register = text.split("## The W0 debt register", 1)[1].split("\n## ", 1)[0]
    rows = len(re.findall(r"^\| \d+ \|", register, re.M))
    stated = re.search(r"the table stands at ([a-z]+)(?:-([a-z]+))?", register)
    assert stated is not None
    tens, unit = stated.groups(default="zero")
    assert _TENS[tens] + _UNITS.index(unit) == rows
