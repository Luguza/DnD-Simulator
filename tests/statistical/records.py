"""Which trials passed on the code they would run now: a digest of that code,
and the file beside each `trials_<class>.py` that keeps the digests
(`docs/decisions.md` § w4j)."""

import ast
import hashlib
import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import fields, is_dataclass
from enum import Enum
from functools import cached_property
from pathlib import Path
from typing import Final, NamedTuple

from trial import Trial

__all__ = ["SAMPLE_SIZE", "Listed", "Sources", "read", "sample", "write"]

SAMPLE_SIZE: Final = 2
"""How many recorded trials a run measures again, however many there are."""

HARNESS: Final = "measure"
CONTENT: Final = ("dndsim.features", "dndsim.content")

_TESTS: Final = Path(__file__).parents[1]


class Sources:
    """The modules under `folders`, each a place imports are looked up in, as they
    are when this is made: a digest is of the code that was imported, whatever
    is edited while the trials run."""

    def __init__(
        self,
        folders: Sequence[Path] = (
            _TESTS.parent / "src",
            _TESTS,
            _TESTS / "statistical",
        ),
    ) -> None:
        self.folders = tuple(folders)
        self._texts = {
            path: path.read_text(encoding="utf-8")
            for folder in self.folders
            for pattern in ("*.py", "*.json")
            for path in folder.rglob(pattern)
        }
        self._trees: dict[Path, ast.Module] = {}
        self._digests: dict[Path, str] = {}

    def digest(self, trial: Trial) -> str:
        """Of all that decides what measuring `trial` finds: its own values, the
        modules of the features in it, the harness, `dndsim` outside the content,
        and what any of them imports. Comments, docstrings and layout are left
        out."""
        types: set[str] = set()
        spelled = _spell(trial, types)
        used = self._engine | self._reached({HARNESS, *types})
        lines = sorted(f"{name} {self._digest(path)}" for name, path in used.items())
        return _sha256("\n".join((*lines, spelled)))

    @cached_property
    def tree(self) -> str:
        """The digest of every Python file and record in the folders, as
        written."""
        found = {
            path.relative_to(folder).as_posix(): text
            for folder in self.folders
            for path, text in self._texts.items()
            if path.is_relative_to(folder)
        }
        return _sha256(
            "\n".join(f"{name} {_sha256(found[name])}" for name in sorted(found))
        )

    @cached_property
    def _engine(self) -> dict[str, Path]:
        """`dndsim` outside the content, and what it imports of the content."""
        names = set()
        for folder in self.folders:
            for path in self._texts:
                if path.is_relative_to(folder / "dndsim") and path.suffix == ".py":
                    parts = path.relative_to(folder).with_suffix("").parts
                    package = parts[-1] == "__init__"
                    names.add(".".join(parts[:-1] if package else parts))
        return self._reached(name for name in names if not _is_content(name))

    def _reached(self, names: Iterable[str]) -> dict[str, Path]:
        """`names` and every module they import."""
        found: dict[str, Path] = {}
        waiting = list(names)
        while waiting:
            name = waiting.pop()
            path = None if name in found else self._find(name)
            if path is not None:
                found[name] = path
                waiting += _packages(name)
                waiting += self._imports(name, path)
        return found

    def _find(self, name: str) -> Path | None:
        place = Path(*name.split("."))
        for folder in self.folders:
            for path in (
                folder / place.with_suffix(".py"),
                folder / place / "__init__.py",
            ):
                if path in self._texts:
                    return path
        return None

    def _imports(self, name: str, path: Path) -> Iterator[str]:
        for node in ast.walk(self._parse(path)):
            if isinstance(node, ast.Import):
                yield from (alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level or node.module is None:
                    raise ValueError(f"{name}: a relative import is not followed")
                yield node.module
                yield from (f"{node.module}.{alias.name}" for alias in node.names)

    def _parse(self, path: Path) -> ast.Module:
        if path not in self._trees:
            self._trees[path] = ast.parse(self._texts[path])
        return self._trees[path]

    def _digest(self, path: Path) -> str:
        if path not in self._digests:
            self._digests[path] = _sha256(_code(self._parse(path)))
        return self._digests[path]


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _is_content(name: str) -> bool:
    return any(name == each or name.startswith(f"{each}.") for each in CONTENT)


def _packages(name: str) -> list[str]:
    parts = name.split(".")
    return [".".join(parts[:end]) for end in range(1, len(parts))]


def _code(tree: ast.Module) -> str:
    """The module without its bare strings, which are all that a docstring is."""
    for node in ast.walk(tree):
        for name in ("body", "orelse", "finalbody"):
            block = getattr(node, name, None)
            if isinstance(block, list):
                kept = [each for each in block if not _is_text(each)]
                setattr(node, name, kept)
    return ast.dump(tree)


def _is_text(node: ast.stmt) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _spell(value: object, types: set[str]) -> str:
    """`value` as text that is the same in every process. The module of each type
    met goes in `types`."""

    def spell(each: object) -> str:
        return _spell(each, types)

    if value is None or type(value) in (bool, int, float, str):
        return repr(value)
    kind = value if isinstance(value, type) else type(value)
    if "<locals>" in kind.__qualname__:
        raise TypeError(f"{kind.__qualname__} is made by a call: no digest can tell it")
    types.add(kind.__module__)
    name = f"{kind.__module__}.{kind.__qualname__}"
    if isinstance(value, type):
        return name
    if isinstance(value, Enum):
        return f"{name}.{value.name}"
    if isinstance(value, Mapping):
        return f"{{{', '.join(f'{spell(k)}: {spell(v)}' for k, v in value.items())}}}"
    if isinstance(value, (tuple, list)):
        return f"{name}({', '.join(map(spell, value))})"
    if isinstance(value, (set, frozenset)):
        return f"{name}({', '.join(sorted(map(spell, value)))})"
    if is_dataclass(value):
        held = (f"{f.name}={spell(getattr(value, f.name))}" for f in fields(value))
        return f"{name}({', '.join(held)})"
    raise TypeError(f"a trial holds {value!r}, which no digest can tell from another")


# --- the files ------------------------------------------------------------------


class Listed(NamedTuple):
    """A trial and the file its record is kept in."""

    trial: Trial
    records: Path


def read(listed: Listed, digest: str) -> tuple[str, ...] | None:
    """What `listed` left unmeasured when it passed on the code of `digest`, or
    `None` if it is not recorded to have."""
    held = _load(listed.records).get(listed.trial.feature.ID, {}).get(digest)
    return None if held is None else tuple(held)


def write(
    listed: Listed,
    unmeasured: Sequence[str],
    trials: Iterable[Listed],
    sources: Sources,
) -> None:
    """Records that `listed` passed, and drops from its file what is no longer
    the digest of one of `trials`."""
    current = {
        (each.trial.feature.ID, sources.digest(each.trial))
        for each in trials
        if each.records == listed.records
    }
    held = _load(listed.records)
    name = listed.trial.feature.ID
    held.setdefault(name, {})[sources.digest(listed.trial)] = list(unmeasured)
    kept = {
        feature: {d: said for d, said in passed.items() if (feature, d) in current}
        for feature, passed in held.items()
    }
    kept = {feature: passed for feature, passed in kept.items() if passed}
    text = json.dumps(kept, indent=2, sort_keys=True)
    listed.records.write_text(f"{text}\n", encoding="utf-8")


def _load(path: Path) -> dict[str, dict[str, list[str]]]:
    if not path.exists():
        return {}
    held: dict[str, dict[str, list[str]]] = json.loads(path.read_text(encoding="utf-8"))
    return held


def sample(trials: Sequence[Listed], tree: str) -> tuple[Listed, ...]:
    """The `SAMPLE_SIZE` of `trials` a run on `tree` measures again."""

    def draw(at: int) -> str:
        return _sha256(f"{tree} {at} {trials[at].trial.feature.ID}")

    return tuple(trials[at] for at in sorted(range(len(trials)), key=draw))[
        :SAMPLE_SIZE
    ]
