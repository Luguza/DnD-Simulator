"""The XPHB species: size, speed, darkvision, the choices and numbers a build's
character takes from it, and traits as prose.

XPHB (2024) "Character Origins". `docs/decisions.md` § w2a, § w4h.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

from dndsim.content.classes import SkillChoice, skill
from dndsim.content.loader import SOURCE, ContentError, Dataset, FeatureText, plain
from dndsim.content.refs import prose
from dndsim.rules.enums import Size

__all__ = ["Species", "species"]

SPECIES: Final = "races.json"

_SIZES: Final = MappingProxyType(
    {
        "T": Size.TINY,
        "S": Size.SMALL,
        "M": Size.MEDIUM,
        "L": Size.LARGE,
        "H": Size.HUGE,
        "G": Size.GARGANTUAN,
    }
)


@dataclass(frozen=True, slots=True)
class Species:
    """A species as printed. `sizes` holds every size a member may choose;
    `darkvision_ft` is 0 for a species without Darkvision."""

    name: str
    sizes: frozenset[Size]
    speed_ft: int
    darkvision_ft: int
    traits: tuple[FeatureText, ...]
    lineages: tuple[str, ...] = ()
    """The options one of which a member chooses: a Dragonborn's dragon, an Elf's
    or a Gnome's lineage, a Goliath's giant, a Tiefling's legacy."""
    lineage_speeds: Mapping[str, int] = field(default_factory=dict)
    """The Speed of a lineage that has another than `speed_ft`."""
    hit_points_per_level: int = 0
    """What a trait adds to the Hit Point maximum for each level."""
    skills: SkillChoice | None = None
    """The skill proficiency a member chooses."""
    origin_feat: bool = False
    """Whether a member chooses an Origin feat beside the background's."""


# "Dragonborn ({{color}})", "Elf; Drow Lineage", "Goliath; Cloud Giant Ancestry".
_LINEAGE: Final = re.compile(r"; (?P<name>.+) (?:Lineage|Ancestry|Legacy)$")
_SPEED: Final = re.compile(r"Your Speed increases to (\d+) feet")
_TOUGHER: Final = re.compile(
    r"Your Hit Point maximum increases by (\d+), and it increases by \1 again "
    r"whenever you gain a level"
)


def _lineages(entry: Any, where: str) -> dict[str, int | None]:
    """Each version `entry` is printed in, with the Speed it prints."""
    found: dict[str, int | None] = {}
    for version in entry.get("_versions", ()):
        if "_implementations" in version:
            for each in version["_implementations"]:
                found[each["_variables"]["color"]] = None
            continue
        match = _LINEAGE.search(version["name"])
        if match is None:
            raise ContentError(f"{where}: cannot read the version {version['name']!r}")
        mods = version["_mod"]["entries"]
        mods = mods if isinstance(mods, list) else [mods]
        text = " ".join(prose(mod["items"]["entries"]) for mod in mods)
        speed = _SPEED.search(text)
        found[match["name"]] = None if speed is None else int(speed[1])
    return found


def _skills(raw: Any, where: str) -> SkillChoice | None:
    if raw is None:
        return None
    (entry,) = raw
    if set(entry) == {"any"}:
        return SkillChoice(int(entry["any"]), None)
    names = entry["choose"]["from"]
    return SkillChoice(
        int(entry["choose"].get("count", 1)),
        frozenset(skill(name, where) for name in names),
    )


def _origin_feat(raw: Any, where: str) -> bool:
    if raw is None:
        return False
    if raw != [{"anyFromCategory": {"category": ["O"], "count": 1}}]:
        raise ContentError(f"{where}: cannot read the feat {raw!r}")
    return True


def _hit_points(traits: Iterable[FeatureText]) -> int:
    found = (_TOUGHER.search(trait.text) for trait in traits)
    return sum(int(match[1]) for match in found if match is not None)


def _species(entry: Any) -> Species:
    name = entry["name"]
    where = f"species {name!r}"
    speed = entry.get("speed")
    if isinstance(speed, dict):
        speed = speed.get("walk")
    try:
        sizes = frozenset(_SIZES[code] for code in entry["size"])
        walk = int(speed)
        darkvision = int(entry.get("darkvision", 0))
        lineages = _lineages(entry, where)
        skills = _skills(entry.get("skillProficiencies"), where)
    except (KeyError, TypeError, ValueError) as error:
        raise ContentError(f"{where} is not shaped as read") from error
    traits = tuple(
        FeatureText(plain(e["name"]), None, prose(e.get("entries", [])))
        for e in entry.get("entries", [])
        if isinstance(e, dict) and "name" in e
    )
    return Species(
        name,
        sizes,
        walk,
        darkvision,
        traits,
        lineages=tuple(lineages),
        lineage_speeds={k: ft for k, ft in lineages.items() if ft is not None},
        hit_points_per_level=_hit_points(traits),
        skills=skills,
        origin_feat=_origin_feat(entry.get("feats"), where),
    )


def species(data: Dataset) -> Mapping[str, Species]:
    """Every XPHB species by name. Raises `ContentError` for a species shaped
    otherwise than read, including one built by copying another (`_copy`)."""
    table: dict[str, Species] = {}
    for entry in data.read(SPECIES)["race"]:
        if entry.get("source") != SOURCE:
            continue
        if "_copy" in entry:
            raise ContentError(f"species {entry['name']!r} is a copy of another")
        table[entry["name"]] = _species(entry)
    return MappingProxyType(dict(sorted(table.items())))
