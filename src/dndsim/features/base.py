"""`Feature`, the base class of every class, subclass, feat and species
feature, and `FEATURE_REGISTRY`, every one of them by id.

A subclass is checked and registered as its class is created
(`docs/decisions.md` § w3d).
"""

import importlib
import pkgutil
from collections.abc import Callable, Mapping, Sequence
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Final, TypeAlias

from dndsim.actions.base import Rider
from dndsim.content.tables import ClassTable, TableValue, table_value
from dndsim.core.dice import Dice
from dndsim.core.errors import FeatureDeclarationError
from dndsim.creatures.creature import Creature
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import Ability

if TYPE_CHECKING:
    from dndsim.actions.base import Action
    from dndsim.engine.world import World

__all__ = [
    "FEATURE_REGISTRY",
    "NO_TABLES",
    "Expectation",
    "Feature",
    "SourceRef",
    "Tables",
    "import_features",
]

SourceRef: TypeAlias = tuple[str, str]
"""`(citation, quoted rules text)`, as in `("XPHB 51", "You have ...")`."""

Tables: TypeAlias = Mapping[tuple[str, str | None], ClassTable]
"""What `content.tables.class_tables()` returns: each class's and subclass's
table, by `(class, subclass)`."""

Expectation: TypeAlias = Mapping[str, float | Callable[[Any], float]]
"""What a feature is worth by each of `MEANS` and `RATES` in
`tests/statistical/measure.py`: a number, or a closed form of the `Inputs` in
`trial.py` beside it."""

NO_TABLES: Final[Tables] = MappingProxyType({})

NO_RAISES: Final[Mapping[str, Ability]] = MappingProxyType({})

FEATURE_REGISTRY: Final[dict[str, type["Feature"]]] = {}
"""Every `Feature` subclass imported so far, by its `ID`."""


class Feature(Rider):
    """A rules feature attached to the creature that has it.

    `creature` is the owner as a `Creature`; `tables` are what
    `table_value()` reads this feature's scaling numbers from.

    A subclass must declare `SOURCE_REF`, and an `ID` no other feature has;
    `FeatureDeclarationError` is raised at class creation otherwise.
    """

    __slots__ = ("_raised", "creature", "lineage", "tables")

    SOURCE_REF: ClassVar[SourceRef]
    """Where the rule is written, and the rules text itself, quoted."""

    CLASS: ClassVar[str | None] = None
    """The class whose table `table_value()` reads, as the XPHB names it."""

    SUBCLASS: ClassVar[str | None] = None
    """The subclass whose table `table_value()` reads, or `None` for the
    class's own."""

    LEVEL: ClassVar[int] = 1
    """The level of `CLASS` (or `SUBCLASS`) at which a character has it."""

    LINEAGES: ClassVar[tuple[str, ...]] = ()
    """The options of its species, by the name the XPHB prints, that give a
    character this feature; `lineage` is the one chosen. Empty for a feature
    that asks for none."""

    RAISED_BY: ClassVar[str | None] = None
    """The feat, by the name the XPHB prints, that `raised` is asked of; `None`
    for a feature that does not ask."""

    MAKES: ClassVar[tuple[str, ...]] = ()
    """The weapons it lets its owner make for one attack, by the name the XPHB
    prints; a build puts them in `Creature.makes`."""

    PARAMS: ClassVar[tuple[Param, ...]] = ()
    """The `with:` parameters an APL entry may pass this feature: under its own
    ids, where `ctx.choices` or the Command's `choices` holds them, and under
    the ids it `RIDES`."""

    NEEDS_HOOK: ClassVar[tuple[str, ...]] = ()
    """Clauses that cannot be expressed at all, as `<what is missing>:
    <clause>`, each naming the debt row that owns it."""

    APPROXIMATED: ClassVar[tuple[str, ...]] = ()
    """Clauses expressed lossily, as `<what is lost>`."""

    BUFF_PROFILE: ClassVar[Perturbation | None] = None
    """What the feature does to its owner and their allies; `None` for one that
    is no buff, or does not fit the vocabulary."""

    DEBUFF_PROFILE: ClassVar[Perturbation | None] = None
    """What the feature does to enemies; `None` as for `BUFF_PROFILE`."""

    EXPECTATION: ClassVar[Expectation | str | None] = None
    """What the feature is worth, worked out from `SOURCE_REF` and never
    computed from `dndsim`; or, as text, why no measure shows it. `None` is a
    feature that has yet to say."""

    COMMANDS: ClassVar[tuple[str, ...]] = ()
    """The action ids of the Commands `commands()` offers."""

    def __init__(
        self,
        owner: Creature,
        *,
        tables: Tables = NO_TABLES,
        lineage: str = "",
        raised: Ability | None = None,
    ) -> None:
        super().__init__(owner)
        self._raised = raised
        self.creature = owner
        self.tables = tables
        self.lineage = lineage

    @classmethod
    def for_owner(
        cls,
        owner: Creature,
        *,
        tables: Tables,
        lineage: str = "",
        raised: Mapping[str, Ability] = NO_RAISES,
    ) -> "Feature":
        """This feature for `owner`, which is handed the `lineage`, and the
        ability its feat `raised`, by the feat's name, only if it asks for one."""
        asked: dict[str, Any] = {}
        if cls.LINEAGES:
            asked["lineage"] = lineage
        if cls.RAISED_BY is not None:
            asked["raised"] = raised.get(cls.RAISED_BY)
        return cls(owner, tables=tables, **asked)

    @property
    def raised(self) -> Ability:
        """The ability the feat `RAISED_BY` increased. Raises
        `FeatureDeclarationError` when it was not handed one."""
        if self._raised is None:
            raise FeatureDeclarationError(
                f"{type(self).__qualname__} asks which ability {self.RAISED_BY!r} "
                "raised and was given none: a build gives the one it chose, and a "
                "golden or a trial passes `raised=`"
            )
        return self._raised

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        _check_source_ref(cls)
        registered = FEATURE_REGISTRY.setdefault(cls.ID, cls)
        if registered is not cls:
            raise FeatureDeclarationError(
                f"{cls.__qualname__}.ID = {cls.ID!r} is already "
                f"{registered.__module__}.{registered.__qualname__}'s. A "
                "feature id names one feature: the damage breakdown, the APL "
                "and the no-op report all find it by that string."
            )

    @classmethod
    def provides(cls) -> frozenset[str]:
        """The APL action ids this feature gives a build: its `COMMANDS` and
        the gate of each of its handlers."""
        gates = (handler.gate for handler in cls.HANDLERS)
        return frozenset(cls.COMMANDS).union(g for g in gates if g is not None)

    def commands(self, world: "World") -> Sequence["Action[Any]"]:
        """The Commands this feature offers its owner now in `world`, legal or
        not; each one's `ID` is in `COMMANDS`."""
        return ()

    def table_value(self, column: str) -> TableValue:
        """`column` of `CLASS`'s table (or `SUBCLASS`'s) at the owner's level.

        Raises `FeatureDeclarationError` when `CLASS` is not declared, and
        `table_value()`'s `KeyError` for a table or column `tables` lacks.
        """
        class_name = self.CLASS
        if class_name is None:
            raise FeatureDeclarationError(
                f"{type(self).__qualname__} reads {column!r} from a table but "
                "declares no CLASS to read it from"
            )
        level = self.creature.stats.level
        return table_value(self.tables, class_name, column, level, self.SUBCLASS)

    def table_int(self, column: str) -> int:
        """`table_value(column)`, which must be a number; `TypeError` if not."""
        value = self.table_value(column)
        if not isinstance(value, int):
            raise TypeError(f"{column!r} holds dice ({value}), not a number")
        return value

    def table_dice(self, column: str) -> Dice:
        """`table_value(column)`, which must be dice; `TypeError` if not."""
        value = self.table_value(column)
        if not isinstance(value, Dice):
            raise TypeError(f"{column!r} holds a number ({value}), not dice")
        return value


def _check_source_ref(cls: type[Feature]) -> None:
    """Refuse a `SOURCE_REF` that is missing, or is not a citation and a quote."""
    declared = getattr(cls, "SOURCE_REF", None)
    if (
        not isinstance(declared, tuple)
        or len(declared) != 2
        or not all(isinstance(part, str) and part.strip() for part in declared)
    ):
        raise FeatureDeclarationError(
            f"{cls.__qualname__}.SOURCE_REF is {declared!r}; a feature declares "
            "SOURCE_REF = (citation, quoted rules text), as in ('XPHB 51', "
            "'You have Resistance to Bludgeoning, Piercing, and Slashing "
            "damage.'). The quote is what the code is reviewed against."
        )


def import_features() -> Mapping[str, type[Feature]]:
    """`FEATURE_REGISTRY` once every module under `dndsim.features` is
    imported, `TEMPLATE` excepted."""
    package = importlib.import_module("dndsim.features")
    for module in pkgutil.walk_packages(package.__path__, "dndsim.features."):
        if module.name != "dndsim.features.TEMPLATE":
            importlib.import_module(module.name)
    return MappingProxyType(FEATURE_REGISTRY)
