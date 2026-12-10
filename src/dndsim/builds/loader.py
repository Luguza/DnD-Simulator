"""Loading a build file into a `Character` and its policy, and arming the two
together in a world.

Every name is checked against the imported content — a `Catalogue`, and the
skills and ability names — and an unknown one fails with suggestions
(DESIGN.md § Failing loudly). `docs/decisions.md` § w2f.
"""

import copyreg
import difflib
import importlib
import pkgutil
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, TypeVar

import yaml
from pydantic import ValidationError

from dndsim import features
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.apl.apl import BEST_SCORED, Apl, Entry, unprovided
from dndsim.apl.expr import AplLoadError, Compiled, compile_condition
from dndsim.apl.schema import NamespaceSchema
from dndsim.builds.schema import BuildSpec, PartySpec
from dndsim.content.backgrounds import Background, backgrounds
from dndsim.content.classes import SKILLS, CharacterClass, classes
from dndsim.content.feats import Feat, feats
from dndsim.content.loader import Dataset
from dndsim.content.species import Species, species
from dndsim.content.tables import class_tables
from dndsim.content.weapons import ammunition, armour, weapons
from dndsim.core.geometry import Cell
from dndsim.core.rng import Rng
from dndsim.creatures.character import BuildError, Character, CharacterBuilder
from dndsim.creatures.stats import Armour, Weapon
from dndsim.engine.world import World
from dndsim.features.base import FEATURE_REGISTRY, NO_TABLES, Feature, Tables
from dndsim.rules.enums import Ability, Size

__all__ = [
    "DEFAULT_APL",
    "Build",
    "Catalogue",
    "Party",
    "arm_character",
    "load_build",
    "load_party",
    "parse_build",
]

DEFAULT_APL = Apl((Entry(BEST_SCORED),))
"""The policy of a build with no `apl:` (DESIGN.md § `best_scored`)."""

_T = TypeVar("_T")


def _proxy(items: dict[Any, Any]) -> MappingProxyType[Any, Any]:
    return MappingProxyType(items)


def _reduce_proxy(proxy: MappingProxyType[Any, Any]) -> tuple[Any, ...]:
    return _proxy, (dict(proxy),)


# A `Catalogue` crosses to the runner's workers by pickle, and the tables it
# carries are read-only views, which do not pickle (`docs/decisions.md` § w3o).
copyreg.pickle(MappingProxyType, _reduce_proxy)


@dataclass(frozen=True, slots=True)
class Catalogue:
    """The imported content a build is checked against, each table by the
    name the XPHB prints."""

    classes: Mapping[str, CharacterClass]
    species: Mapping[str, Species]
    backgrounds: Mapping[str, Background]
    feats: Mapping[str, Feat]
    weapons: Mapping[str, Weapon]
    armour: Mapping[str, Armour]
    ammunition: frozenset[str] = frozenset()
    tables: Tables = field(default_factory=lambda: NO_TABLES)
    """Each class's and subclass's table, which a feature reads its scaling
    numbers from."""
    version: str | None = None
    """The content version: the upstream commit SHA the tables were imported
    at, `None` for tables not imported from a dataset."""

    @classmethod
    def from_dataset(cls, data: Dataset) -> "Catalogue":
        """Every table, imported from `data`."""
        return cls(
            classes=classes(data),
            species=species(data),
            backgrounds=backgrounds(data),
            feats=feats(data),
            weapons=weapons(data),
            armour=armour(data),
            ammunition=ammunition(data),
            tables=class_tables(data),
            version=data.version,
        )


@dataclass(frozen=True, slots=True)
class Build:
    """A loaded build: its spec, its compiled policy, the builder its
    characters come from, and the features each has, in attachment order,
    with the tables they read."""

    spec: BuildSpec
    apl: Apl
    _builder: CharacterBuilder
    features: tuple[type[Feature], ...] = ()
    tables: Tables = field(default_factory=lambda: NO_TABLES)

    @property
    def provides(self) -> frozenset[str]:
        """The action ids this build's features add to the APL's vocabulary."""
        return frozenset(feature.ID for feature in self.features)

    def character(self, position: Cell) -> Character:
        """A fresh character of this build at `position`, its features
        attached in order."""
        character = self._builder.build(position)
        for feature in self.features:
            attached = feature(character, tables=self.tables)
            character.attach(attached)
            character.command_sources.append(attached)
        return character

    def with_apl(self, apl: Apl) -> "Build":
        """This build with `apl` in place of its own. Raises `AplLoadError`
        for an entry attacking with a weapon the build neither holds nor
        carries, or taking an action no Command and no feature of the build
        provides."""
        _check_actions(self.spec.name, apl, self.provides)
        _check_weapons(self.spec.name, apl, self.character(Cell(0, 0)))
        return Build(self.spec, apl, self._builder, self.features, self.tables)


@dataclass(frozen=True, slots=True)
class Party:
    """A loaded party: its members' builds in the order written, and the
    compiled retreat condition, `None` for never."""

    members: tuple[Build, ...]
    retreat_when: Compiled | None


def _lookup(table: Mapping[str, _T] | Iterable[str], name: str, what: str) -> Any:
    names = list(table)
    if name in names:
        return table[name] if isinstance(table, Mapping) else name
    close = difflib.get_close_matches(name, names, n=3)
    hint = f"; did you mean {' or '.join(map(repr, close))}?" if close else ""
    raise BuildError(f"unknown {what} {name!r}{hint}")


_ABILITIES = {ability.name.lower(): ability for ability in Ability}


def _abilities(written: Mapping[str, int], what: str) -> dict[Ability, int]:
    return {_lookup(_ABILITIES, k, what): v for k, v in written.items()}


def parse_build(text: str) -> BuildSpec:
    """The build file `text`, shape-checked. Raises `BuildError`."""
    try:
        return BuildSpec.model_validate(yaml.safe_load(text))
    except yaml.YAMLError as error:
        raise BuildError(f"a build file is not YAML:\n{error}") from None
    except ValidationError as error:
        raise BuildError(f"a build file is not shaped as read:\n{error}") from None


def load_build(spec: BuildSpec, catalogue: Catalogue) -> Build:
    """Check every choice in `spec` against `catalogue` and compile its
    policy. Raises `BuildError`, or `AplLoadError` for the policy."""
    cls = _lookup(catalogue.classes, spec.class_, "class")
    builder = CharacterBuilder(
        spec.name, cls, spec.level, _abilities(spec.abilities, "ability")
    )
    size = None if spec.size is None else _lookup(_SIZES, spec.size, "size")
    builder.species(_lookup(catalogue.species, spec.species, "species"), size)
    builder.background(
        _lookup(catalogue.backgrounds, spec.background, "background"),
        _abilities(spec.background_increases, "ability"),
    )
    builder.skills(_lookup(SKILLS, name, "skill") for name in spec.skills)
    if spec.subclass is not None:
        builder.subclass(_lookup(cls.subclasses, spec.subclass, "subclass"))
    if spec.fighting_style is not None:
        builder.fighting_style(_lookup(catalogue.feats, spec.fighting_style, "feat"))
    if spec.weapon_mastery:
        builder.masteries(
            _lookup(catalogue.weapons, name, "weapon") for name in spec.weapon_mastery
        )
    for choice in spec.feats:
        increases = choice.increases
        builder.feat(
            choice.level,
            _lookup(catalogue.feats, choice.feat, "feat"),
            None if increases is None else _abilities(increases, "ability"),
        )
    kit = spec.equipment
    carried: dict[Weapon, int] = {}
    pieces: dict[str, int] = {}
    for name, count in kit.carried.items():
        if name in catalogue.ammunition:
            pieces[name] = count
            continue
        if name not in catalogue.weapons:
            _lookup([*catalogue.weapons, *catalogue.ammunition], name, "item")
        carried[catalogue.weapons[name]] = count
    builder.equip(
        armoury=catalogue.weapons.values(),
        weapon=None
        if kit.weapon is None
        else _lookup(catalogue.weapons, kit.weapon, "weapon"),
        two_handed=kit.two_handed,
        off_hand=None
        if kit.off_hand is None
        else _lookup(catalogue.weapons, kit.off_hand, "weapon"),
        carried=carried,
        ammunition=pieces,
        armour=None
        if kit.armour is None
        else _lookup(catalogue.armour, kit.armour, "armour"),
        shield=kit.shield,
    )
    attached = _features(spec, cls)
    provided = frozenset(feature.ID for feature in attached)
    apl = (
        DEFAULT_APL
        if spec.apl is None
        else Apl((Entry.from_mapping(row) for row in spec.apl), actions=provided)
    )
    build = Build(spec, apl, builder, attached, catalogue.tables)
    # Built once here so that a choice its level owes fails at load.
    _check_weapons(spec.name, apl, build.character(Cell(0, 0)))
    return build


@cache
def _registry() -> Mapping[str, type[Feature]]:
    """`FEATURE_REGISTRY`, once every feature module is imported; the
    template, which is not a feature, is not."""
    template = f"{features.__name__}.TEMPLATE"
    for module in pkgutil.walk_packages(features.__path__, f"{features.__name__}."):
        if module.name != template:
            importlib.import_module(module.name)
    return FEATURE_REGISTRY


def _features(spec: BuildSpec, cls: CharacterClass) -> tuple[type[Feature], ...]:
    """The features `spec` names, in order. Raises `BuildError` for an unknown
    id, one named twice, or one of another class or subclass."""
    found: list[type[Feature]] = []
    for name in spec.features:
        feature: type[Feature] = _lookup(_registry(), name, "feature")
        if feature in found:
            raise BuildError(f"{spec.name} names feature {name!r} twice")
        owner = feature.CLASS
        if owner is not None and owner != cls.name:
            raise BuildError(
                f"{name!r} is a {owner} feature, and {spec.name} is a {cls.name}"
            )
        subclass = feature.SUBCLASS
        if subclass is not None and subclass != spec.subclass:
            raise BuildError(
                f"{name!r} is a {subclass} feature, and {spec.name}'s subclass "
                f"is {spec.subclass}"
            )
        found.append(feature)
    return tuple(found)


def _check_actions(name: str, apl: Apl, provided: frozenset[str]) -> None:
    for action in sorted(unprovided(apl, provided)):
        close = difflib.get_close_matches(action, sorted(provided), n=1)
        hint = f"; did you mean {close[0]!r}?" if close else ""
        raise AplLoadError(
            f"an APL entry takes {action!r}, which no Command and no feature of "
            f"{name} provides; its features provide {sorted(provided)}{hint}"
        )


def _check_weapons(name: str, apl: Apl, character: Character) -> None:
    held = {weapon.name for weapon in (*character.held, *character.stowed)}
    for weapon in apl.weapons - held:
        raise AplLoadError(
            f"an APL entry attacks with {weapon!r}, which {name} neither "
            f"holds nor carries; it has {sorted(held)}"
        )


_SIZES = {size.value: size for size in Size}


def load_party(path: Path, catalogue: Catalogue) -> Party:
    """The party file at `path`, each member's build loaded from its path
    relative to it. Raises `BuildError`, or `AplLoadError` for a policy or the
    retreat condition."""
    try:
        spec = PartySpec.model_validate(yaml.safe_load(path.read_text()))
    except ValidationError as error:
        raise BuildError(f"{path} is not shaped as read:\n{error}") from None
    members = tuple(
        load_build(parse_build((path.parent / member).read_text()), catalogue)
        for member in spec.members
    )
    retreat = (
        None
        if spec.retreat_when is None
        else compile_condition(spec.retreat_when, NamespaceSchema())
    )
    return Party(members, retreat)


def arm_character(character: Character, apl: Apl, world: World, *, rng: Rng) -> Apl:
    """Bind `apl` to `character` in `world`, make it the gate of the
    character's dispatcher, and attach the opportunity attack it answers.
    Returns the bound policy, for the turn loop. Call once per character."""
    bound = apl.bind(character, world)
    character.dispatcher.bind(gate=bound)
    character.attach(
        OpportunityAttacks(
            character,
            world=world,
            rng=rng,
            trigger=bound.namespace.trigger,
            policy=bound,
        )
    )
    return bound
