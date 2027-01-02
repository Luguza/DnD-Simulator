"""The importer against the fetched XPHB data, asked deliberately.

Needs `python -m dndsim.content.fetch` first; run with `pytest -m content`.
Without the data, `Dataset()` raises rather than the test passing on nothing.
"""

import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from dndsim.builds.loader import Catalogue, load_party
from dndsim.content.backgrounds import Background, backgrounds
from dndsim.content.classes import CharacterClass, SkillChoice, classes
from dndsim.content.feats import Feat, FeatCategory, feats
from dndsim.content.fetch import PINNED
from dndsim.content.loader import SOURCE, Dataset, plain
from dndsim.content.refs import (
    class_features,
    class_files,
    maneuvers,
    subclass_features,
)
from dndsim.content.species import Species, species
from dndsim.content.tables import class_tables, table_value
from dndsim.content.weapons import (
    NOT_IMPORTED,
    armour,
    made_weapons,
    masteries,
    weapons,
)
from dndsim.core.dice import Dice
from dndsim.core.geometry import Cell
from dndsim.creatures.stats import Armour, Weapon
from dndsim.features.base import import_features
from dndsim.rules.enums import Mastery
from origin_fixtures import (
    ABILITY_SCORE_IMPROVEMENT,
    ALERT,
    BARBARIAN,
    BARBARIAN_TABLE,
    BLESSED_WARRIOR,
    DEFENSE,
    DRAGONBORN,
    DWARF,
    ELF,
    FIGHTER,
    GOLIATH,
    GREAT_WEAPON_FIGHTING,
    GREAT_WEAPON_MASTER,
    HEAVILY_ARMORED,
    HEAVY_ARMOR_MASTER,
    HUMAN,
    KEEN_MIND,
    LIGHTLY_ARMORED,
    MANEUVERS,
    MARTIAL_WEAPON_TRAINING,
    MEDIUM_ARMOR_MASTER,
    MODERATELY_ARMORED,
    OBSERVANT,
    RESILIENT,
    ROGUE,
    SAVAGE_ATTACKER,
    SKILL_EXPERT,
    SKILLED,
    SOLDIER,
    TOUGH,
    WAR_CASTER,
    WEAPON_MASTER,
)
from weapon_fixtures import (
    BLOWGUN,
    BREASTPLATE,
    CHAIN_MAIL,
    DAGGER,
    DART,
    GREATSWORD,
    HAND_CROSSBOW,
    HANDAXE,
    LEATHER_ARMOR,
    LONGBOW,
    LONGSWORD,
    MAUL,
    PLATE_ARMOR,
    PSYCHIC_BLADE,
    RAPIER,
    SHORTSWORD,
)

pytestmark = pytest.mark.content

ROOT = Path(__file__).resolve().parents[2]

SOURCE_CODE = re.compile(r"\b(?:X?PHB|EFA|XMM|XDMG)\b")
"""A source abbreviation, which a tag read at the wrong segment prints."""

CLASSES = (
    "Barbarian",
    "Bard",
    "Cleric",
    "Druid",
    "Fighter",
    "Monk",
    "Paladin",
    "Ranger",
    "Rogue",
    "Sorcerer",
    "Warlock",
    "Wizard",
)


def slug(name: str) -> str:
    name = re.sub(r"\s*\(Cost: .*\)$", "", plain(name))
    return re.sub(r"[^a-z0-9]+", "_", re.sub("['’]", "", name.lower())).strip("_")


@pytest.fixture(scope="module")
def data() -> Dataset:
    return Dataset()


def test_the_dataset_is_the_pinned_commit(data: Dataset) -> None:
    assert data.version == PINNED


def test_all_38_xphb_weapons_are_imported_or_declared(data: Dataset) -> None:
    table = weapons(data)
    assert len(table) + len(NOT_IMPORTED) == 38
    assert table["Greatsword"].damage == Dice(2, 6)
    assert table["Longbow"].range_ft == (150, 600)
    assert table["Whip"].reach_ft == 10
    assert table["Blowgun"].damage == 1


def test_the_melee_ranged_column_parts_a_dart_from_a_dagger(data: Dataset) -> None:
    """Both are Finesse, Thrown and 20/60; only the column differs."""
    table = weapons(data)
    assert table["Dart"].ranged
    assert not table["Dagger"].ranged


@pytest.mark.parametrize(
    "fixture",
    [
        GREATSWORD,
        MAUL,
        LONGBOW,
        DAGGER,
        DART,
        HANDAXE,
        BLOWGUN,
        LONGSWORD,
        RAPIER,
        HAND_CROSSBOW,
        SHORTSWORD,
    ],
    ids=lambda weapon: weapon.name,
)
def test_each_weapon_fixture_is_its_imported_entry(
    data: Dataset, fixture: Weapon
) -> None:
    """The default suite and `-m bench` stand on hand-written copies; this is
    what keeps them the table's (`docs/decisions.md` § w2f2)."""
    assert weapons(data)[fixture.name] == fixture


@pytest.mark.parametrize(
    "fixture",
    [CHAIN_MAIL, PLATE_ARMOR, BREASTPLATE, LEATHER_ARMOR],
    ids=lambda armour: armour.name,
)
def test_each_armour_fixture_is_its_imported_entry(
    data: Dataset, fixture: Armour
) -> None:
    assert armour(data)[fixture.name] == fixture


def test_the_psychic_blade_is_the_one_weapon_off_the_table(data: Dataset) -> None:
    assert dict(made_weapons(data)) == {"Psychic Blade": PSYCHIC_BLADE}
    assert "Psychic Blade" not in weapons(data)


def test_heavy_armour_carries_the_printed_strength(data: Dataset) -> None:
    table = armour(data)
    assert len(table) == 12
    assert {
        name: a.strength_requirement
        for name, a in table.items()
        if a.strength_requirement
    } == {
        "Chain Mail": 13,
        "Splint Armor": 15,
        "Plate Armor": 15,
    }


def test_the_eight_masteries_match(data: Dataset) -> None:
    assert masteries(data) == frozenset(Mastery)


def test_the_barbarian_table_fixture_is_its_imported_table(data: Dataset) -> None:
    assert class_tables(data)[("Barbarian", None)] == BARBARIAN_TABLE


def test_every_class_table_imports_and_its_slots_agree(data: Dataset) -> None:
    tables = class_tables(data)
    assert {cls for cls, sub in tables if sub is None} == set(CLASSES)
    assert table_value(tables, "Barbarian", "Rage Damage", 9) == 3
    assert table_value(tables, "Rogue", "Sneak Attack", 11) == Dice(6, 6)
    assert table_value(tables, "Monk", "Martial Arts", 17) == Dice(1, 12)


def test_the_ten_species_import(data: Dataset) -> None:
    table = species(data)
    assert len(table) == 10
    assert table["Goliath"].speed_ft == 35


def test_no_5etools_markup_escapes_a_feature(data: Dataset) -> None:
    texts = [f for cls in CLASSES for f in class_features(data, cls)]
    texts += subclass_features(data, "Barbarian", "Berserker")
    texts += [t for s in species(data).values() for t in s.traits]
    leaked = [
        f.name
        for f in texts
        if "{@" in f.text + f.name or SOURCE_CODE.search(f.text + f.name)
    ]
    assert texts
    assert leaked == []


def test_every_weapon_is_simple_or_martial(data: Dataset) -> None:
    table = weapons(data)
    assert sum(w.martial for w in table.values()) == 24
    assert not table["Dagger"].martial
    assert table["Rapier"].martial


def test_every_class_imports_its_facts(data: Dataset) -> None:
    table = classes(data)
    assert set(table) == set(CLASSES)
    assert table["Barbarian"].hit_die == Dice(1, 12)
    assert table["Paladin"].fighting_style_level == 2
    assert table["Monk"].weapon_mastery_level is None
    assert table["Monk"].weapon_masteries == ()
    assert table["Paladin"].weapon_masteries == (2,) * 20
    assert [c.name for c in table.values() if not c.masters_ranged] == ["Barbarian"]
    assert table["Bard"].skills.options is None


def test_the_subclasses_that_add_skills(data: Dataset) -> None:
    """XPHB "Battle Master" (Student of War), "College of Lore" (Bonus
    Proficiencies), "Fey Wanderer" (Otherworldly Glamour) and "Warrior of Mercy"
    (Implements of Mercy)."""
    table = classes(data)
    chosen = {
        subclass: choice
        for each in table.values()
        for subclass, choice in each.subclass_skill_choices.items()
    }
    assert chosen == {
        "Battle Master": SkillChoice(1, table["Fighter"].skills.options),
        "College of Lore": SkillChoice(3, None),
        "Fey Wanderer": SkillChoice(
            1, frozenset({"deception", "performance", "persuasion"})
        ),
    }
    taught = {n: c.subclass_skills for n, c in table.items() if c.subclass_skills}
    assert taught == {"Monk": {"Warrior of Mercy": frozenset({"insight", "medicine"})}}
    extra = {n: c.extra_skill_level for n, c in table.items() if c.extra_skill_level}
    assert extra == {"Barbarian": 3}


def test_the_expertise_each_class_gives(data: Dataset) -> None:
    """XPHB "Bard", "Ranger" and "Rogue" (Expertise, Deft Explorer), and "Wizard"
    (Scholar)."""
    given = {n: c.expertise for n, c in classes(data).items() if c.expertise}
    one, two = SkillChoice(1, None), SkillChoice(2, None)
    scholar = frozenset(
        {"arcana", "history", "investigation", "medicine", "nature", "religion"}
    )
    assert given == {
        "Bard": ((2, two), (9, two)),
        "Ranger": ((2, one), (9, two)),
        "Rogue": ((1, two), (6, two)),
        "Wizard": ((2, SkillChoice(1, scholar)),),
    }


def test_each_lineage_a_feature_is_for_is_one_of_its_species(data: Dataset) -> None:
    offered = {slug(s.name): s.lineages for s in species(data).values()}
    asked = [f for f in import_features().values() if f.LINEAGES]
    for feature in asked:
        assert set(feature.LINEAGES) <= set(offered[feature.ID.split(".")[1]])


def test_class_weapon_training_reads_the_filter(data: Dataset) -> None:
    """XPHB Rogue and Monk "Core Traits": Martial weapons with Finesse or
    Light, and with Light."""
    table, arms = classes(data), weapons(data)
    rogue = {n for n, w in arms.items() if w.martial and table["Rogue"].trained_with(w)}
    monk = {n for n, w in arms.items() if w.martial and table["Monk"].trained_with(w)}
    assert rogue == {"Rapier", "Scimitar", "Shortsword", "Whip", "Hand Crossbow"}
    assert monk == {"Scimitar", "Shortsword", "Hand Crossbow"}
    assert table["Rogue"].trained_with(arms["Dagger"])
    assert not table["Wizard"].trained_with(arms["Longsword"])


def test_the_sixteen_backgrounds_name_origin_feats(data: Dataset) -> None:
    table, feat_table = backgrounds(data), feats(data)
    assert len(table) == 16
    for background in table.values():
        assert feat_table[background.feat].category is FeatCategory.ORIGIN
    assert table["Acolyte"].feat_option == "Cleric"


def test_the_feats_import_by_category(data: Dataset) -> None:
    table = feats(data)
    counts = {c: sum(f.category is c for f in table.values()) for c in FeatCategory}
    assert counts == {
        FeatCategory.ORIGIN: 10,
        FeatCategory.GENERAL: 43,
        FeatCategory.FIGHTING_STYLE: 12,
        FeatCategory.EPIC_BOON: 12,
    }
    assert table["Blessed Warrior"].class_name == "Paladin"
    assert table["Ability Score Improvement"].repeatable


@pytest.mark.parametrize(
    "fixture",
    [
        BARBARIAN,
        FIGHTER,
        ROGUE,
        SOLDIER,
        ALERT,
        SAVAGE_ATTACKER,
        DEFENSE,
        GREAT_WEAPON_FIGHTING,
        GREAT_WEAPON_MASTER,
        ABILITY_SCORE_IMPROVEMENT,
        HEAVY_ARMOR_MASTER,
        WAR_CASTER,
        WEAPON_MASTER,
        BLESSED_WARRIOR,
        LIGHTLY_ARMORED,
        MODERATELY_ARMORED,
        HEAVILY_ARMORED,
        MARTIAL_WEAPON_TRAINING,
        KEEN_MIND,
        MEDIUM_ARMOR_MASTER,
        OBSERVANT,
        RESILIENT,
        SKILLED,
        SKILL_EXPERT,
        TOUGH,
        DRAGONBORN,
        DWARF,
        ELF,
        HUMAN,
        GOLIATH,
    ],
    ids=lambda record: record.name,
)
def test_each_origin_fixture_is_its_imported_entry(
    data: Dataset, fixture: CharacterClass | Background | Feat | Species
) -> None:
    """The default suite stands on hand-written copies (`docs/decisions.md`
    § w2a2, § w2f)."""
    if isinstance(fixture, Species):
        assert replace(species(data)[fixture.name], traits=()) == fixture
    elif isinstance(fixture, CharacterClass):
        assert classes(data)[fixture.name] == fixture
    elif isinstance(fixture, Background):
        assert backgrounds(data)[fixture.name] == fixture
    else:
        assert feats(data)[fixture.name] == fixture


def test_the_maneuver_fixture_is_the_imported_twenty(data: Dataset) -> None:
    """The five of another book are not among them (`docs/decisions.md` § w4d2)."""
    assert maneuvers(data) == MANEUVERS


def test_the_example_builds_load_against_the_import(data: Dataset) -> None:
    """The AC falls out of the imported equipment (`docs/decisions.md` § w2f):
    Chain Mail 16; Leather Armor 11 + Dexterity 17's +3."""
    builds = Path(__file__).parents[2] / "builds"
    party = load_party(builds / "party.yaml", Catalogue.from_dataset(data))
    fighter, rogue = (build.character(Cell(0, 0)) for build in party.members)
    assert (fighter.armour_class, fighter.max_hp, fighter.speed_ft) == (16, 44, 30)
    assert (rogue.armour_class, rogue.max_hp) == (14, 24)


def _feature_ids(data: Dataset) -> set[str]:
    """The id `docs/feature-hook-map.md` gives each XPHB entry it covers."""

    def xphb(file: Any, key: str) -> list[Any]:
        return [entry for entry in file.get(key, []) if entry.get("source") == SOURCE]

    ids: set[str] = set()
    for file in class_files(data):
        for f in xphb(file, "classFeature"):
            ids.add(f"{slug(f['className'])}.{slug(f['name'])}")
        for f in xphb(file, "subclassFeature"):
            subclass = slug(f["subclassShortName"])
            ids.add(f"{slug(f['className'])}.{subclass}.{slug(f['name'])}")
    kinds = {"EI": "invocation", "MV:B": "maneuver", "MM": "metamagic"}
    for f in xphb(data.read("optionalfeatures.json"), "optionalfeature"):
        ids.add(f"{kinds[f['featureType'][0]]}.{slug(f['name'])}")
    ids.update(f"feat.{slug(name)}" for name in feats(data))
    ids.update(f"mastery.{mastery.value}" for mastery in masteries(data))
    for one in species(data).values():
        ids.update(f"species.{slug(one.name)}.{slug(t.name)}" for t in one.traits)
    boons = [
        boon
        for trait in species(data)["Goliath"].traits
        for boon in re.findall(r"^(.+) \(\w+ Giant\)\.", trait.text, re.MULTILINE)
    ]
    assert len(boons) == 6
    ids.update(f"species.goliath.{slug(boon)}" for boon in boons)
    return ids


def test_every_feature_has_a_row_in_the_hook_map(data: Dataset) -> None:
    text = (ROOT / "docs" / "feature-hook-map.md").read_text("utf-8")
    features = text.split("\n## Features\n", 1)[1]
    mapped = set(re.findall(r"^\| ([a-z0-9_.]+) \|", features, re.MULTILINE))
    assert mapped - {"feature_id"} == _feature_ids(data)
