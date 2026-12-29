"""The no-op detector: which handlers of authored content the golden suite
never saw return `APPLIED` (DESIGN.md § Failing loudly — layered).

`silent_handlers()` runs `tests/golden/` in a process of its own with this
module as a pytest plugin, which writes down what applied
(`docs/decisions.md` § w3b).
"""

import json
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dndsim.core.errors import DndSimError
from dndsim.hooks.dispatch import BoundHandler, Dispatcher
from dndsim.hooks.source import HookSource

if TYPE_CHECKING:
    import pytest

__all__ = ["GoldenSuiteError", "silent_handlers"]

_OPTION: Final = "--applied-handlers"


class GoldenSuiteError(DndSimError):
    """The golden suite did not pass, so what it left silent says nothing."""


def silent_handlers(
    root: Path, sources: Iterable[type[HookSource]]
) -> tuple[tuple[type[HookSource], str], ...]:
    """Each handler of `sources`, as `(source, name)`, that never returned
    `APPLIED` in the golden suite of the repository at `root`. Raises
    `GoldenSuiteError` when the suite does not pass."""
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "applied.json"
        run = subprocess.run(
            [
                sys.executable,
                *("-m", "pytest", "tests/golden", "-q"),
                *("-p", __name__, "-p", "no:cacheprovider"),
                f"{_OPTION}={report}",
            ],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if run.returncode:
            raise GoldenSuiteError(
                f"the golden suite does not pass:\n{run.stdout}{run.stderr}"
            )
        applied = {tuple(row) for row in json.loads(report.read_text("utf-8"))}
    return tuple(
        (source, handler.name)
        for source in sources
        for handler in source.HANDLERS
        if _key(source, handler.name) not in applied
    )


def _key(source: type[HookSource], handler: str) -> tuple[str, str, str]:
    return source.__module__, source.__qualname__, handler


# --- the plugin -----------------------------------------------------------------

_bound: Final[list[BoundHandler]] = []
"""Every handler the run has attached, each with its own count."""


def pytest_addoption(parser: "pytest.Parser") -> None:
    parser.addoption(_OPTION, required=True, help="where to write what applied")


def pytest_configure(config: "pytest.Config") -> None:
    attach = Dispatcher.attach

    def attach_and_keep(self: Dispatcher, source: HookSource) -> None:
        attach(self, source)
        for spec in {handler.spec for handler in source.HANDLERS}:
            _bound.extend(b for b in self.listened[spec] if b.source is source)

    Dispatcher.attach = attach_and_keep  # type: ignore[method-assign]


def pytest_sessionfinish(session: "pytest.Session") -> None:
    applied = {_key(type(b.source), b.handler.name) for b in _bound if b.applied}
    path = Path(session.config.getoption(_OPTION))
    path.write_text(json.dumps(sorted(applied)), encoding="utf-8")
