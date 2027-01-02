"""`Param`, one `with:` parameter a feature's APL entry may pass, and
`compile_with()`, which checks an entry's against them and compiles each
(`docs/decisions.md` § w3d, § w3u)."""

import difflib
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from dndsim.apl.expr import (
    AplLoadError,
    Compiled,
    compile_move,
    compile_param,
    compile_selector,
)
from dndsim.apl.moving import PolicyHeading
from dndsim.apl.namespace import Namespace
from dndsim.apl.schema import Kind, NamespaceSchema

__all__ = ["Param", "check_with", "compile_with"]

_NAME: Final = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True, slots=True)
class Param:
    """A parameter by the name a `with:` key gives it, and what it sets.

    Its value is a number or a truth value; or one of `options`, written as the
    name itself; or, when it `selects`, the creatures a selector picks, in
    order, as a tuple; or, when it `moves`, where a granted walk goes, written
    as a `move:` clause, which is `None` for `hold` and otherwise `MoveUpTo`'s
    `to`. An entry that leaves it out gets `default`, written as the entry would
    write it, and is refused when there is none.

    Raises `ValueError` for a name that is not a lowercase identifier, for a
    default that is not one of `options`, and for a parameter of two kinds.
    """

    name: str
    summary: str
    options: tuple[str, ...] = ()
    selects: bool = False
    moves: bool = False
    default: str | None = None

    def __post_init__(self) -> None:
        if not _NAME.match(self.name):
            raise ValueError(
                f"param {self.name!r} is not a lowercase identifier, which is "
                "what a `with:` key is written as"
            )
        if bool(self.options) + self.selects + self.moves > 1:
            raise ValueError(
                f"param {self.name!r} is one of an option, a selector and a move"
            )
        if self.options and self.default not in (None, *self.options):
            raise ValueError(
                f"param {self.name!r} defaults to {self.default!r}, which is not "
                f"one of {self.options}"
            )

    def compile(self, text: str, schema: NamespaceSchema) -> Compiled:
        """`text` as this parameter's value. Raises `AplLoadError`."""
        if self.options:
            if text not in self.options:
                close = difflib.get_close_matches(text, self.options, n=1)
                hint = f"; did you mean {close[0]!r}?" if close else ""
                raise AplLoadError(
                    f"{self.name} is one of {', '.join(self.options)}, not "
                    f"{text!r}{hint}"
                )
            return Compiled(text, Kind.OPTION, frozenset(), lambda namespace: text)
        if self.moves:
            clause = compile_move(text, schema)
            selector = clause.selector
            return Compiled(
                text,
                Kind.MOVE,
                frozenset() if selector is None else selector.reads,
                lambda namespace: (
                    None if selector is None else PolicyHeading(clause, namespace)
                ),
            )
        if not self.selects:
            return compile_param(text, schema)
        selector = compile_selector(text, schema)
        picks = selector.fn if selector.kind is Kind.GROUP else _alone(selector.fn)
        return Compiled(text, Kind.GROUP, selector.reads, picks)


def _alone(pick: Callable[[Namespace], Any]) -> Callable[[Namespace], Any]:
    def picked(namespace: Namespace) -> tuple[Any, ...]:
        creature = pick(namespace)
        return () if creature is None else (creature,)

    return picked


def check_with(
    feature_id: str, declared: Iterable[Param], written: Iterable[str]
) -> None:
    """Raise `AplLoadError` for the first of `written` that `declared` does
    not name, with the closest declared name as a suggestion."""
    names = [param.name for param in declared]
    for key in written:
        if key not in names:
            close = difflib.get_close_matches(key, names, n=1)
            hint = f"; did you mean {close[0]!r}?" if close else ""
            accepted = ", ".join(names) if names else "none"
            raise AplLoadError(
                f"{feature_id} takes no `with:` parameter {key!r} (it takes "
                f"{accepted}){hint}"
            )


def compile_with(
    action: str,
    declared: Iterable[Param],
    written: Mapping[str, str],
    schema: NamespaceSchema,
) -> tuple[tuple[str, Compiled], ...]:
    """`written`, the `with:` parameters of an entry for `action`, compiled
    against `declared`, the defaults of those left out included. Raises
    `AplLoadError` for one not declared, one with no default left out, and one
    that does not compile."""
    declared = tuple(declared)
    check_with(action, declared, written)
    compiled: list[tuple[str, Compiled]] = []
    for param in declared:
        text = written.get(param.name, param.default)
        if text is None:
            raise AplLoadError(
                f"an APL entry for {action} gives no {param.name!r}, which has no "
                f"default: {param.summary}"
            )
        compiled.append((param.name, param.compile(text, schema)))
    return tuple(compiled)
