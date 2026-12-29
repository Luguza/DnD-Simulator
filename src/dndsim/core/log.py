"""The structured event log: records as tuples, formatting left to the reporter.

A record is `(kind, *fields)`, written by the code that knows what happened.
`LogLevel.SUMMARY` skips the per-roll records a writer marks as such; the
writer asks `log.full` before building one. A `FULL` log also credits each
record to the handlers behind it, as
`CreditedRecord.by`. Why records hold names rather
than objects, and why `write` and `full` are shaped for the hot path, is in
`docs/decisions.md` § w1i; the credit is § w3w.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from typing import Protocol, TypeAlias

__all__ = ["CreditedRecord", "EventLog", "LogLevel", "Record", "Stamp", "Stamped"]

Record: TypeAlias = tuple[object, ...]
"""One record: `(kind, *fields)`, with `kind` a lowercase string."""


class CreditedRecord(tuple[object, ...]):
    """One record of a `FULL` log: `(kind, *fields)`, equal to the plain tuple.

    `by` is the source ids of the handlers behind it, each once: whichever was
    running when it was written, then those that applied while what it reports
    was being decided. Empty for what no handler had a hand in.
    """

    by: tuple[str, ...]


class LogLevel(Enum):
    """How much an `EventLog` keeps. Values are the CLI's spellings."""

    SUMMARY = "summary"
    FULL = "full"


class Stamped(Protocol):
    """What says which source is acting now, or that none is."""

    @property
    def source(self) -> str | None: ...


@dataclass(frozen=True, slots=True)
class Stamp:
    """One source, acting for as long as this is entered."""

    source: str | None


class EventLog:
    """An append-only sequence of records, in the order they were written.

    `write(record)` appends one. `full` is `level is LogLevel.FULL`, and the
    records of such a log are read back as `CreditedRecord`s. Nothing on a log
    can be assigned after construction, so the two cannot disagree. `running`
    is one cell, holding whose stamp a `FULL` log credits what is written now
    to; `applied(source)` notes that a handler changed the event under way, and
    `mark()` is now, for a later `credit()` of what starts here.
    """

    __slots__ = (
        "_applications",
        "_credits",
        "_level",
        "_records",
        "applied",
        "full",
        "mark",
        "running",
        "write",
    )

    _applications: list[str]
    # Of each record of a `FULL` log: who was running, where in `_applications`
    # the handlers that changed it begin and end, and who else did.
    _credits: list[tuple[str | None, int, int, tuple[str, ...]]]
    _level: LogLevel
    _records: list[Record]
    applied: Callable[[str], None]
    full: bool
    mark: Callable[[], int]
    running: list[Stamped | None]
    write: Callable[[Record], None]

    def __init__(self, level: LogLevel = LogLevel.FULL) -> None:
        records: list[Record] = []
        applications: list[str] = []
        full = level is LogLevel.FULL
        fix = object.__setattr__
        fix(self, "_applications", applications)
        fix(self, "_credits", [])
        fix(self, "_level", level)
        fix(self, "_records", records)
        fix(self, "applied", applications.append)
        fix(self, "full", full)
        fix(self, "mark", applications.__len__)
        fix(self, "running", [None])
        fix(self, "write", self.credit if full else records.append)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"EventLog.{name} is fixed at construction")

    def credit(
        self,
        record: Record,
        since: int | None = None,
        until: int | None = None,
        *,
        named: tuple[str, ...] = (),
    ) -> None:
        """Append `record`, credited to the handler running now and, with
        `since`, to every one that applied after `mark()` returned it, as far as
        `until`, another mark, or now; and to `named`, which changed it before
        that."""
        self._records.append(record)
        if self.full:
            stamp = self.running[0]
            now = self.mark() if until is None else until
            self._credits.append(
                (
                    None if stamp is None else stamp.source,
                    now if since is None else since,
                    now,
                    named,
                )
            )

    def since(self, mark: int) -> tuple[str, ...]:
        """Who applied after `mark()` returned `mark`."""
        return tuple(self._applications[mark:])

    @contextmanager
    def attributed(self, source: str) -> Iterator[None]:
        """Credit what is written in the `with` block to `source`."""
        running = self.running
        was = running[0]
        running[0] = Stamp(source)
        try:
            yield
        finally:
            running[0] = was

    @property
    def level(self) -> LogLevel:
        return self._level

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[Record]:
        if not self.full:
            return iter(self._records)
        return map(self._credited, self._records, self._credits)

    def _credited(
        self, record: Record, credit: tuple[str | None, int, int, tuple[str, ...]]
    ) -> CreditedRecord:
        running, since, until, named = credit
        credited = CreditedRecord(record)
        credited.by = tuple(
            dict.fromkeys(
                source
                for source in (running, *named, *self._applications[since:until])
                if source is not None
            )
        )
        return credited

    @property
    def records(self) -> tuple[Record, ...]:
        """Every record so far, as a snapshot later writes do not reach."""
        return tuple(self)

    def clear(self) -> None:
        """Drop every record, keeping the level."""
        self._records.clear()
        self._credits.clear()
        self._applications.clear()
