"""`Param`, one `with:` parameter a feature's APL entry may pass, and
`check_with()`, the load-time check against them (`docs/decisions.md` § w3d)."""

import difflib
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

from dndsim.apl.expr import AplLoadError

__all__ = ["Param", "check_with"]

_NAME: Final = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True, slots=True)
class Param:
    """A parameter by the name a `with:` key gives it, and what it sets.

    Raises `ValueError` for a name that is not a lowercase identifier.
    """

    name: str
    summary: str

    def __post_init__(self) -> None:
        if not _NAME.match(self.name):
            raise ValueError(
                f"param {self.name!r} is not a lowercase identifier, which is "
                "what a `with:` key is written as"
            )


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
