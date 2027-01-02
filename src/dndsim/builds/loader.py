"""Loading a build file into a `Character` and its policy, and arming the two
together in a world.

Every name is checked against the imported content — a `Catalogue`, and the
skills and ability names — and an unknown one fails with suggestions
(DESIGN.md § Failing loudly). `docs/decisions.md` § w2f.
"""

import difflib
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import ValidationError

from dndsim.actions.base import LINEAGE
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.apl.apl import BEST_SCORED, Apl, Entry, unprovided
from dndsim.apl.expr import AplLoadError, Compiled, compile_condition
from dndsim.apl.schema import NamespaceSchema
from dndsim.builds.schema import BuildSpec, PartySpec
from dndsim.content.backgrounds import Background, backgrounds
from dndsim.content.classes import SKILLS, CharacterClass, classes
from dndsim.content.feats import Feat, feats
from dndsim.content.loader import Dataset
from dndsim.content.refs import maneuvers
from dndsim.content.species import Species, species
from dndsim.content.tables import class_tables
from dndsim.content.weapons import ammunition, armour, made_weapons, weapons
from dndsim.core.geometry import Cell
from dndsim.core.rng import Rng
from dndsim.creatures.character import BuildError, Character, CharacterBuilder
from dndsim.creatures.stats import Armour, Weapon
from dndsim.engine.world import World
from dndsim.features.base import Feature, Tables, import_features
from dndsim.features.params import Param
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
    maneuvers: frozenset[str] = frozenset()
    made: Mapping[str, Weapon] = field(default_factory=dict)
    """The weapons a feature makes for an attack, which no build is equipped
    with."""
    tables: Tables = field(default_factory=dict)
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
            maneuvers=maneuvers(data),
            made=made_weapons(data),
            tables=dict(class_tables(data)),
            version=data.version,
        )


@dataclass(frozen=True, slots=True)
class Build:
    """A loaded build: its spec, its compiled policy, the builder its
    characters come from, and the features each is given."""

    spec: BuildSpec
    apl: Apl
    _builder: CharacterBuilder
    features: tuple[type[Feature], ...] = ()
    tables: Tables = field(default_factory=dict)

    @property
    def provides(self) -> frozenset[str]:
        """The APL action ids this build's features give it."""
        return frozenset().union(*(feature.provides() for feature in self.features))

    @property
    def params(self) -> dict[str, tuple[Param, ...]]:
        """What the `with:` of an APL entry may pass, by action id."""
        return _params(self.features)

    def character(self, position: Cell) -> Character:
        """A fresh character of this build at `position`, its features
        attached in the order the build names them."""
        character = self._builder.build(position)
        for feature in self.features:
            character.attach(
                feature.for_owner(
                    character,
                    tables=self.tables,
                    lineage=self.spec.lineage or "",
                    raised=character.raised,
                )
            )
        return character

    def with_apl(self, apl: Apl) -> "Build":
        """This build with the entries of `apl`, compiled against its own
        features' parameters, in place of its own. Raises `AplLoadError`
        for an entry whose action no Command and none of this build's
        features provides, or attacking with a weapon the build neither
        holds nor carries nor makes."""
        _check_actions(self.spec.name, apl, self.provides)
        apl = Apl(apl.entries, actions=self.provides, params=self.params)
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


def _skills(written: Iterable[str]) -> list[str]:
    return [_lookup(SKILLS, name, "skill") for name in written]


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
    people = _lookup(catalogue.species, spec.species, "species")
    builder.species(people, size)
    background = _lookup(catalogue.backgrounds, spec.background, "background")
    builder.background(
        background,
        _abilities(spec.background_increases, "ability"),
        _lookup(catalogue.feats, background.feat, "feat"),
        _skills(spec.background_feat_skills),
    )
    if spec.lineage is not None:
        builder.lineage(_lookup(people.lineages, spec.lineage, "lineage"))
    if spec.origin_feat is not None:
        builder.origin_feat(
            _lookup(catalogue.feats, spec.origin_feat, "feat"),
            _skills(spec.origin_feat_skills),
        )
    elif spec.origin_feat_skills:
        raise BuildError(f"{spec.name} names skills for no `origin_feat`")
    builder.skills(_skills(spec.skills))
    if spec.species_skill is not None:
        builder.species_skill(_lookup(SKILLS, spec.species_skill, "skill"))
    short: str | None = None
    if spec.subclass is not None:
        short = _lookup(cls.subclasses, spec.subclass, "subclass")
        builder.subclass(spec.subclass)
    if spec.subclass_skills:
        builder.subclass_skills(_skills(spec.subclass_skills))
    if spec.extra_skill is not None:
        builder.extra_skill(_lookup(SKILLS, spec.extra_skill, "skill"))
    if spec.expertise:
        builder.expertise(_skills(spec.expertise))
    if spec.fighting_style is not None:
        builder.fighting_style(_lookup(catalogue.feats, spec.fighting_style, "feat"))
    if spec.additional_fighting_style is not None:
        builder.additional_fighting_style(
            _lookup(catalogue.feats, spec.additional_fighting_style, "feat")
        )
    if spec.maneuvers:
        builder.maneuvers(
            _lookup(catalogue.maneuvers, name, "maneuver") for name in spec.maneuvers
        )
    if spec.weapon_mastery:
        builder.masteries(
            _lookup(catalogue.weapons, name, "weapon") for name in spec.weapon_mastery
        )
    for choice in spec.feats:
        increases, mastery = choice.increases, choice.weapon_mastery
        builder.feat(
            choice.level,
            _lookup(catalogue.feats, choice.feat, "feat"),
            None if increases is None else _abilities(increases, "ability"),
            None if mastery is None else _lookup(catalogue.weapons, mastery, "weapon"),
            _skills(choice.skills),
            None
            if choice.expertise is None
            else _lookup(SKILLS, choice.expertise, "skill"),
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
    features = _features(spec, short, builder.feats)
    builder.makes(
        _lookup(catalogue.made, name, "weapon a feature makes")
        for feature in features
        for name in feature.MAKES
    )
    provided = frozenset().union(*(feature.provides() for feature in features))
    params = _params(features)
    apl = (
        DEFAULT_APL
        if spec.apl is None
        else Apl(
            (Entry.from_mapping(row) for row in spec.apl),
            actions=provided,
            params=params,
        )
    )
    build = Build(spec, apl, builder, features, catalogue.tables)
    # Built once here so that a choice its level owes, or a table a feature
    # reads, fails at load.
    _check_weapons(spec.name, apl, build.character(Cell(0, 0)))
    return build


def _word(name: str) -> str:
    """`name`, as the XPHB prints it, as a part of a feature id."""
    return re.sub("[^a-z]+", "_", re.sub("['’]", "", name.lower()))


def _check_had(name: str, spec: BuildSpec, had: Mapping[str, Iterable[str]]) -> None:
    """Refuse the feature `name` if it is of a maneuver, a feat or a species that
    is not among those of its kind the character has, `had` by kind."""
    kind, _, rest = name.partition(".")
    if kind not in had or rest.partition(".")[0] in map(_word, had[kind]):
        return
    raise BuildError(
        f"{name!r} is of a {kind} {spec.name} does not have; it has {list(had[kind])}"
    )


def _features(
    spec: BuildSpec, subclass: str | None, feats: Iterable[str]
) -> tuple[type[Feature], ...]:
    """The feature classes `spec` names, each checked against the class and
    the subclass, `subclass` by its short name, it is written for, against the
    maneuvers, the `feats` and the species the character has, and for the Commands
    it adds to."""
    registry = import_features()
    had = {
        "maneuver": spec.maneuvers,
        "feat": tuple(feats),
        "species": (spec.species,),
    }
    found: list[type[Feature]] = []
    for name in spec.features:
        feature: type[Feature] = _lookup(registry, name, "feature")
        if feature in found:
            raise BuildError(f"{spec.name} names the feature {name!r} twice")
        if feature.CLASS not in (None, spec.class_) or feature.SUBCLASS not in (
            None,
            subclass,
        ):
            raise BuildError(
                f"{name!r} is a {_written(feature.SUBCLASS, feature.CLASS)} "
                f"feature, and {spec.name} is a "
                f"{_written(subclass, spec.class_)}"
            )
        if spec.level < feature.LEVEL:
            raise BuildError(
                f"{name!r} is had from level {feature.LEVEL}, and {spec.name} "
                f"is level {spec.level}"
            )
        _check_had(name, spec, had)
        if feature.LINEAGES and spec.lineage not in feature.LINEAGES:
            raise BuildError(
                f"{name!r} is for {' or '.join(feature.LINEAGES)}, and the lineage "
                f"of {spec.name} is {spec.lineage}"
            )
        found.append(feature)
    commands = {
        ridden
        for feature in found
        for command in feature.COMMANDS
        for ridden in LINEAGE.get(command, frozenset({command}))
    }
    for feature in found:
        for ridden in feature.RIDES:
            if ridden not in commands:
                raise BuildError(
                    f"{feature.ID!r} adds to {ridden!r}, which no feature of "
                    f"{spec.name} offers"
                )
    return tuple(found)


def _params(features: Iterable[type[Feature]]) -> dict[str, tuple[Param, ...]]:
    """Each action id's `with:` parameters: those of the feature that provides
    it or a Command it subclasses, and of each that rides either, in the
    build's order. Raises `BuildError` for two of one name."""
    features = tuple(features)
    actions = sorted(frozenset().union(*(each.provides() for each in features)))
    found: dict[str, tuple[Param, ...]] = {}
    for action in actions:
        ids = LINEAGE.get(action, frozenset()) | {action}
        named: dict[str, Param] = {}
        for feature in features:
            if ids.isdisjoint(feature.provides().union(feature.RIDES)):
                continue
            for param in feature.PARAMS:
                if param.name in named:
                    raise BuildError(
                        f"two features take the `with:` parameter {param.name!r} "
                        f"on {action}; {feature.ID!r} is the second"
                    )
                named[param.name] = param
        found[action] = tuple(named.values())
    return found


def _written(*names: str | None) -> str:
    return " ".join(name for name in names if name)


def _check_actions(name: str, apl: Apl, provided: frozenset[str]) -> None:
    for action in sorted(unprovided(apl, provided)):
        raise AplLoadError(
            f"an APL entry takes {action!r}, which neither a Command nor any "
            f"feature of {name} provides; its features provide {sorted(provided)}"
        )


def _check_weapons(name: str, apl: Apl, character: Character) -> None:
    arms = (*character.held, *character.stowed, *character.makes)
    held = {weapon.name for weapon in arms}
    for weapon in apl.weapons - held:
        raise AplLoadError(
            f"an APL entry attacks with {weapon!r}, which {name} neither "
            f"holds nor carries nor makes; it has {sorted(held)}"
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
