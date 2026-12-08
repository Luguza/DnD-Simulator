"""`Feature`, the base of every class, subclass, feat, mastery and species
feature.

A feature is a `HookSource` built from `FeatureParams` and carrying the rules
text it implements: `__init_subclass__` refuses, with
`FeatureDeclarationError`, a class that does not quote its own `source_ref`
(DESIGN.md § Failing loudly; `docs/decisions.md` § w3d).
"""

import re
from typing import Any, ClassVar, Final

from dndsim.core.errors import FeatureDeclarationError
from dndsim.creatures.creature import Creature
from dndsim.features.params import FeatureParams
from dndsim.hooks.source import HookSource

__all__ = ["Feature"]

_CITATION: Final = re.compile(r"^[A-Z]{3,5} \d+$")


class Feature(HookSource):
    """Something a build has that answers when the engine asks.

    `owner` is the creature that has it and `params` what it was built from.
    """

    __slots__ = ("params",)

    owner: Creature

    source_ref: ClassVar[tuple[str, str]]
    """`(citation, quotation)`: the book and page, as in `"XPHB 51"`, and the
    rules sentences this class implements, quoted. Every class declares its
    own."""

    NEEDS_HOOK: ClassVar[tuple[str, ...]] = ()
    """Clauses that cannot be expressed at all, as `<what is missing>:
    <clause>`, each naming the debt row that owns it."""

    APPROXIMATED: ClassVar[tuple[str, ...]] = ()
    """Clauses expressed lossily, as `<what is lost>`."""

    def __init__(self, owner: Creature, params: FeatureParams) -> None:
        super().__init__(owner)
        self.params = params

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        _check_source_ref(cls)


def _check_source_ref(cls: type[Feature]) -> None:
    """Refuse a class whose own `source_ref` is missing or not a quotation.

    Read from `cls.__dict__`, not `cls.source_ref`: an inherited one quotes the
    base's rules.
    """
    ref = cls.__dict__.get("source_ref")
    if ref is None:
        raise FeatureDeclarationError(
            f"{cls.__name__} declares no source_ref. A feature quotes the rules "
            "it implements — source_ref = ('XPHB 51', '<the sentences>') — so "
            "that a reviewer reads the code against the book, not against what "
            "the author remembered of it."
        )
    if (
        not isinstance(ref, tuple)
        or len(ref) != 2
        or not all(isinstance(part, str) for part in ref)
    ):
        raise FeatureDeclarationError(
            f"{cls.__name__}.source_ref = {ref!r} is not (citation, quotation)"
        )
    citation, quotation = ref
    if not _CITATION.match(citation):
        raise FeatureDeclarationError(
            f"{cls.__name__}.source_ref cites {citation!r}; a citation is a book "
            "and a page, as in 'XPHB 51'"
        )
    if not quotation.strip():
        raise FeatureDeclarationError(
            f"{cls.__name__}.source_ref cites {citation} and quotes nothing; "
            "the quotation is what the code is checked against"
        )
