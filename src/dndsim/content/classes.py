"""The XPHB classes' facts a build is checked against: hit die, saving throws,
weapon and armour training, skill choices, and the levels of the features that
ask the player to choose.

XPHB (2024) "Classes". `docs/decisions.md` § w2a2, § w4m.
"""

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Final

from dndsim.content.loader import SOURCE, ContentError, Dataset, plain
from dndsim.content.refs import MANEUVER, class_files
from dndsim.content.tables import class_table
from dndsim.content.weapons import CATEGORIES
from dndsim.core.dice import Dice
from dndsim.creatures.stats import Weapon
from dndsim.rules.constants import MAX_CHARACTER_LEVEL
from dndsim.rules.enums import Ability, WeaponProperty

__all__ = [
    "SKILLS",
    "ArmourTraining",
    "CharacterClass",
    "SkillChoice",
    "WeaponTraining",
    "classes",
    "skill",
]

SKILLS: Final = frozenset(
    {
        "acrobatics",
        "animal handling",
        "arcana",
        "athletics",
        "deception",
        "history",
        "insight",
        "intimidation",
        "investigation",
        "medicine",
        "nature",
        "perception",
        "performance",
        "persuasion",
        "religion",
        "sleight of hand",
        "stealth",
        "survival",
    }
)
"""The 18 XPHB skills, by the lowercase name every record here uses."""


class ArmourTraining(Enum):
    """One kind of armour a class is trained with."""

    LIGHT = "light"
    MEDIUM = "medium"
    HEAVY = "heavy"
    SHIELD = "shield"


@dataclass(frozen=True, slots=True)
class WeaponTraining:
    """Simple or Martial weapons, narrowed to those with any of `properties`
    when it is not empty."""

    martial: bool
    properties: frozenset[WeaponProperty] = frozenset()

    def covers(self, weapon: Weapon) -> bool:
        """Whether `weapon` is one this entry trains."""
        return weapon.martial == self.martial and (
            not self.properties or not self.properties.isdisjoint(weapon.properties)
        )


@dataclass(frozen=True, slots=True)
class SkillChoice:
    """Choose `count` skills from `options`; `None` is any skill."""

    count: int
    options: frozenset[str] | None


@dataclass(frozen=True, slots=True)
class CharacterClass:
    """A class as its table and Core Traits print it.

    `weapon_training` is a union: a weapon is trained if any entry covers it.
    The `*_level(s)` fields are the class levels whose features grant the
    choice: `ability_score_improvement_levels` is every such level,
    `subclass_level` always exists, and `fighting_style_level` and
    `weapon_mastery_level` are `None` for a class without the feature.
    `subclasses` holds the XPHB subclasses' names as printed, each with the
    short name its features and table go by ("Path of the Berserker",
    "Berserker"). `additional_styles` holds the class level at which a
    subclass, by its name as printed, grants another Fighting Style feat, and
    `maneuvers` how many maneuvers one knows, by class level from 1.
    `subclass_skills` holds the skills one is proficient in from
    `subclass_level` on, and `subclass_skill_choices` the choice one has then.
    `extra_skill_level` is the level at which it is proficient in one more of
    `skills`, `None` for a class without that. `expertise` pairs each level that
    gives Expertise with the choice of it.
    """

    name: str
    hit_die: Dice
    saving_throws: frozenset[Ability]
    weapon_training: tuple[WeaponTraining, ...]
    armour_training: frozenset[ArmourTraining]
    skills: SkillChoice
    ability_score_improvement_levels: tuple[int, ...]
    subclass_level: int
    fighting_style_level: int | None
    weapon_mastery_level: int | None
    subclasses: Mapping[str, str] = field(default_factory=dict)
    additional_styles: Mapping[str, int] = field(default_factory=dict)
    maneuvers: Mapping[str, tuple[int, ...]] = field(default_factory=dict)
    subclass_skills: Mapping[str, frozenset[str]] = field(default_factory=dict)
    subclass_skill_choices: Mapping[str, SkillChoice] = field(default_factory=dict)
    weapon_masteries: tuple[int, ...] = ()
    """How many kinds of weapon Weapon Mastery is used with, by class level
    from 1; empty for a class without the feature."""
    masters_ranged: bool = True
    """Whether a Ranged weapon may be one of them."""
    extra_skill_level: int | None = None
    expertise: tuple[tuple[int, SkillChoice], ...] = ()

    def trained_with(self, weapon: Weapon) -> bool:
        """Whether this class's weapon training covers `weapon`."""
        return any(entry.covers(weapon) for entry in self.weapon_training)


# "Martial weapons that have the {@filter Finesse or Light|items|type=martial
# weapon|property=finesse;light} property": the filter's query is what is read.
_NARROWED: Final = re.compile(
    r"(?P<kind>Simple|Martial) weapons that have the "
    r"\{@filter [^|{}]+\|items\|(?P<query>[^{}]+)\} property"
)

_ASI: Final = "Ability Score Improvement"
_FIGHTING_STYLE: Final = "Fighting Style"
_ADDITIONAL_STYLE: Final = "Additional Fighting Style"
_WEAPON_MASTERY: Final = "Weapon Mastery"


def _property(name: str, where: str) -> WeaponProperty:
    try:
        return WeaponProperty(name.strip().replace("-", "_").replace(" ", "_"))
    except ValueError:
        raise ContentError(f"{where}: no weapon property {name!r}") from None


def _narrowed(text: str, where: str) -> WeaponTraining:
    match = _NARROWED.fullmatch(text)
    if match is None:
        raise ContentError(f"{where}: cannot read the weapon training {text!r}")
    query: dict[str, str] = {}
    for segment in match["query"].split("|"):
        key, sep, value = segment.partition("=")
        if not sep or key in query:
            raise ContentError(f"{where}: cannot read the filter {segment!r}")
        query[key] = value
    if set(query) != {"type", "property"}:
        raise ContentError(f"{where}: the filter in {text!r} is not type+property")
    martial = match["kind"] == "Martial"
    if query["type"] != f"{match['kind'].lower()} weapon":
        raise ContentError(f"{where}: {text!r} filters another category")
    properties = frozenset(_property(p, where) for p in query["property"].split(";"))
    return WeaponTraining(martial, properties)


def _weapon_training(raw: Any, where: str) -> tuple[WeaponTraining, ...]:
    out: list[WeaponTraining] = []
    for entry in raw or ():
        if isinstance(entry, str) and entry in CATEGORIES:
            out.append(WeaponTraining(CATEGORIES[entry]))
        elif isinstance(entry, str):
            out.append(_narrowed(entry, where))
        else:
            raise ContentError(f"{where}: cannot read the weapon training {entry!r}")
    return tuple(out)


def _armour_training(raw: Any, where: str) -> frozenset[ArmourTraining]:
    try:
        return frozenset(ArmourTraining(entry) for entry in raw or ())
    except (TypeError, ValueError) as error:
        raise ContentError(f"{where}: cannot read the armour training") from error


def skill(name: Any, where: str) -> str:
    """`name` checked against `SKILLS`. Raises `ContentError` otherwise."""
    if not isinstance(name, str) or name not in SKILLS:
        raise ContentError(f"{where}: no skill {name!r}")
    return name


def _skills(raw: Any, where: str) -> SkillChoice:
    if not isinstance(raw, list) or len(raw) != 1 or not isinstance(raw[0], dict):
        raise ContentError(f"{where}: cannot read the skill choice {raw!r}")
    (entry,) = raw
    if set(entry) == {"any"}:
        return SkillChoice(int(entry["any"]), None)
    choose = entry.get("choose")
    if set(entry) != {"choose"} or set(choose) != {"from", "count"}:
        raise ContentError(f"{where}: cannot read the skill choice {raw!r}")
    options = frozenset(skill(name, where) for name in choose["from"])
    return SkillChoice(int(choose["count"]), options)


def _grant_levels(entry: Any, where: str) -> dict[str, list[int]]:
    """Each feature name in `classFeatures` with every level it is listed at."""
    levels: dict[str, list[int]] = {}
    for feature in entry["classFeatures"]:
        ref = feature["classFeature"] if isinstance(feature, dict) else feature
        parts = ref.split("|")
        if len(parts) < 4 or not parts[3].isdigit():
            raise ContentError(f"{where}: cannot read the feature {ref!r}")
        levels.setdefault(parts[0], []).append(int(parts[3]))
    return levels


def _at_most_one(levels: dict[str, list[int]], name: str, where: str) -> int | None:
    found = levels.get(name, [])
    if len(found) > 1:
        raise ContentError(f"{where}: {name} is gained at {found}")
    return found[0] if found else None


# "the {@variantrule ...|mastery properties} of two kinds of ..."
_KINDS: Final = re.compile(r"mastery properties\}? of (?P<count>\w+) kinds of")
_COUNTS: Final = {"one": 1, "two": 2, "three": 3, "four": 4}
_FILTER: Final = re.compile(r"\{@filter [^|{}]+\|items\|(?P<query>[^{}]+)\}")
_MELEE_ONLY: Final = "melee weapon=sand"


def _weapon_masteries(
    entry: Any, texts: Iterable[Any], level: int | None, where: str
) -> tuple[tuple[int, ...], bool]:
    """How many kinds of weapon each class level masters, and whether a Ranged
    one may be among them. The number is the class table's column, or, for a
    class without it, the one the feature prints."""
    if level is None:
        return (), True
    printed = [
        text["entries"][0]
        for text in texts
        if text["name"] == _WEAPON_MASTERY
        and text.get("source") == SOURCE
        and text["className"] == entry["name"]
    ]
    kinds = _KINDS.search(printed[0]) if len(printed) == 1 else None
    if kinds is None or kinds["count"] not in _COUNTS:
        raise ContentError(f"{where}: cannot read {_WEAPON_MASTERY} in {printed!r}")
    first = _COUNTS[kinds["count"]]
    queries = [match["query"] for match in _FILTER.finditer(printed[0])]
    melee = [_MELEE_ONLY in query.split(";") for query in queries]
    if not melee or any(melee) is not all(melee):
        raise ContentError(f"{where}: which weapons {_WEAPON_MASTERY} is for")
    before = (0,) * (level - 1)
    table = class_table(entry).columns.get(_WEAPON_MASTERY)
    if table is None:
        return before + (first,) * (MAX_CHARACTER_LEVEL - len(before)), not melee[0]
    counts = tuple(n for n in table if isinstance(n, int))
    if len(counts) != len(table) or counts[level - 1] != first:
        raise ContentError(
            f"{where}: {_WEAPON_MASTERY} prints {first}, and its column {table}"
        )
    return counts, not melee[0]


def _additional_styles(
    subclasses: Mapping[str, str], texts: Iterable[Any], where: str
) -> dict[str, int]:
    """The level of each subclass's Additional Fighting Style feature."""
    names = {short: name for name, short in subclasses.items()}
    levels: dict[str, int] = {}
    for text in texts:
        if text["name"] != _ADDITIONAL_STYLE or text.get("source") != SOURCE:
            continue
        short, level = text.get("subclassShortName"), text.get("level")
        if short not in names or names[short] in levels or not isinstance(level, int):
            raise ContentError(f"{where}: cannot read {_ADDITIONAL_STYLE} of {short!r}")
        levels[names[short]] = level
    return levels


_TAUGHT: Final = re.compile(r"You gain proficiency in the (.+?) and (.+?) skills")
_STUDENT: Final = re.compile(
    r"gain proficiency in one skill of your choice from the skills available to"
)
_ANY_SKILLS: Final = re.compile(
    r"You gain proficiency with (?P<count>\w+) skills of your choice"
)
_ONE_OF: Final = re.compile(
    r"gain proficiency in one of these skills of your choice: (?P<names>[^.]+)\."
)
_EXTRA_SKILL: Final = re.compile(
    r"You gain proficiency in another skill of your choice from the skill list"
)
_EXPERT: Final = re.compile(
    r"(?:You gain Expertise in|Choose) (?P<count>\w+) of your skill proficiencies",
    re.IGNORECASE,
)
_SCHOLAR: Final = re.compile(
    r"Choose one of the following skills in which you have proficiency: "
    r"(?P<names>[^.]+)\. You have Expertise in the chosen skill"
)


def _listed(names: str, where: str) -> frozenset[str]:
    """The skills of "Arcana, History, or Religion"."""
    found = re.split(r",? or |, ", names)
    return frozenset(skill(name.lower(), where) for name in found)


def _lines(node: Any) -> Iterator[str]:
    """Every line printed in `node`, without what it refers to."""
    if isinstance(node, str):
        yield plain(node)
    elif isinstance(node, list):
        for each in node:
            yield from _lines(each)
    elif isinstance(node, dict):
        yield from _lines(node.get("entries", []))


def _own_texts(entry: Any, texts: Iterable[Any]) -> list[tuple[int, str]]:
    """The level and the words of each of the class's own XPHB features."""
    return [
        (int(text["level"]), " ".join(_lines(text.get("entries", []))))
        for text in texts
        if text.get("source") == SOURCE
        and text["className"] == entry["name"]
        and text.get("classSource") == SOURCE
    ]


def _expertise(
    texts: Iterable[tuple[int, str]], where: str
) -> tuple[tuple[int, SkillChoice], ...]:
    """The Expertise each level gives, in level order."""
    found: list[tuple[int, SkillChoice]] = []
    for level, text in texts:
        if "Expertise" not in text:
            continue
        listed, free = _SCHOLAR.search(text), _EXPERT.search(text)
        if listed is not None:
            choice = SkillChoice(1, _listed(listed["names"], where))
        elif free is not None and free["count"] in _COUNTS:
            choice = SkillChoice(_COUNTS[free["count"]], None)
        else:
            raise ContentError(f"{where}: cannot read the Expertise in {text!r}")
        found.append((level, choice))
    return tuple(sorted(found, key=lambda each: each[0]))


def _subclass_skills(
    subclasses: Mapping[str, str], texts: Iterable[Any], chosen: SkillChoice, where: str
) -> tuple[dict[str, frozenset[str]], dict[str, SkillChoice]]:
    """The two skills each subclass teaches outright, and those each lets its
    character choose (`docs/decisions.md` § w4h, § w4m)."""
    names = {short: name for name, short in subclasses.items()}
    taught: dict[str, frozenset[str]] = {}
    choices: dict[str, SkillChoice] = {}
    for text in texts:
        name = names.get(text.get("subclassShortName"))
        if name is None or text.get("source") != SOURCE:
            continue
        lines = [e for e in text.get("entries", ()) if isinstance(e, str)]
        printed = " ".join(map(plain, lines))
        match = _TAUGHT.search(printed)
        if match is not None:
            taught[name] = frozenset(skill(s.lower(), where) for s in match.groups())
        if _STUDENT.search(printed):
            choices[name] = SkillChoice(1, chosen.options)
        free, listed = _ANY_SKILLS.search(printed), _ONE_OF.search(printed)
        if free is not None:
            choices[name] = SkillChoice(_COUNTS[free["count"]], None)
        if listed is not None:
            choices[name] = SkillChoice(1, _listed(listed["names"], where))
    return taught, choices


def _maneuvers(entry: Any) -> tuple[int, ...] | None:
    """How many maneuvers a subclass's `entry` knows at each class level from 1,
    or `None` for one that learns none."""
    found = [
        progression["progression"]
        for progression in entry.get("optionalfeatureProgression", ())
        if MANEUVER in progression["featureType"]
    ]
    if not found:
        return None
    if len(found) > 1 or not isinstance(found[0], dict):
        raise ContentError(f"cannot read the maneuvers of {entry['name']!r}")
    known, counts = 0, []
    for level in range(1, MAX_CHARACTER_LEVEL + 1):
        known = found[0].get(str(level), known)
        counts.append(known)
    return tuple(counts)


def _class(
    entry: Any,
    subclasses: Mapping[str, str],
    known: Mapping[str, tuple[int, ...]],
    texts: Iterable[Any],
    subclass_texts: Iterable[Any],
) -> CharacterClass:
    name = entry["name"]
    where = f"class {name!r}"
    try:
        hd = entry["hd"]
        if hd["number"] != 1:
            raise ContentError(f"{where}: a hit die of {hd!r}")
        hit_die = Dice(1, int(hd["faces"]))
        saves = frozenset(Ability(code) for code in entry["proficiency"])
        proficiencies = entry["startingProficiencies"]
        weapon_training = _weapon_training(proficiencies.get("weapons"), where)
        armour_training = _armour_training(proficiencies.get("armor"), where)
        skills = _skills(proficiencies.get("skills"), where)
        levels = _grant_levels(entry, where)
    except (KeyError, TypeError, ValueError) as error:
        raise ContentError(f"{where} is not shaped as read: {error!r}") from error
    if len(saves) != 2:
        raise ContentError(f"{where}: {len(saves)} saving throws, not two")
    subclass = _at_most_one(levels, f"{name} Subclass", where)
    if subclass is None:
        raise ContentError(f"{where}: no {name} Subclass feature")
    mastery = _at_most_one(levels, _WEAPON_MASTERY, where)
    masteries, ranged = _weapon_masteries(entry, texts, mastery, where)
    taught, choices = _subclass_skills(subclasses, subclass_texts, skills, where)
    own = _own_texts(entry, texts)
    extra = [level for level, text in own if _EXTRA_SKILL.search(text)]
    if len(extra) > 1:
        raise ContentError(f"{where}: one more skill at each of {extra}")
    return CharacterClass(
        name=name,
        hit_die=hit_die,
        saving_throws=saves,
        weapon_training=weapon_training,
        armour_training=armour_training,
        skills=skills,
        ability_score_improvement_levels=tuple(sorted(levels.get(_ASI, []))),
        subclass_level=subclass,
        fighting_style_level=_at_most_one(levels, _FIGHTING_STYLE, where),
        weapon_mastery_level=mastery,
        subclasses=subclasses,
        additional_styles=_additional_styles(subclasses, subclass_texts, where),
        maneuvers=known,
        subclass_skills=taught,
        subclass_skill_choices=choices,
        weapon_masteries=masteries,
        masters_ranged=ranged,
        extra_skill_level=extra[0] if extra else None,
        expertise=_expertise(own, where),
    )


def classes(data: Dataset) -> Mapping[str, CharacterClass]:
    """Every XPHB class by name. Raises `ContentError` for a class shaped
    otherwise than read, including a weapon training it cannot parse."""
    table: dict[str, CharacterClass] = {}
    for file in class_files(data):
        printed = [
            entry
            for entry in file.get("subclass", [])
            if entry.get("source") == SOURCE and entry.get("classSource") == SOURCE
        ]
        subclasses = {entry["name"]: entry["shortName"] for entry in printed}
        known = {
            entry["name"]: counts
            for entry in printed
            if (counts := _maneuvers(entry)) is not None
        }
        for entry in file.get("class", []):
            if entry.get("source") == SOURCE:
                table[entry["name"]] = _class(
                    entry,
                    subclasses,
                    known,
                    file.get("classFeature", []),
                    file.get("subclassFeature", []),
                )
    return MappingProxyType(dict(sorted(table.items())))
