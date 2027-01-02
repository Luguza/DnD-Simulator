"""The imported classes, species, backgrounds and feats the default suite
stands on.

CI holds no fetched data, so these are hand-written; `tests/content/` asserts
each equals its imported entry (`docs/decisions.md` § w2a2). A species
fixture carries no traits: the loader reads none, and the test compares the
rest.
"""

from types import MappingProxyType
from typing import Final

from dndsim.content.backgrounds import Background
from dndsim.content.classes import (
    ArmourTraining,
    CharacterClass,
    SkillChoice,
    WeaponTraining,
)
from dndsim.content.feats import Feat, FeatCategory, Prerequisite
from dndsim.content.species import Species
from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.rules.enums import Ability, Size, WeaponProperty

_SIMPLE: Final = WeaponTraining(martial=False)
_FIGHTER_SKILLS: Final = frozenset(
    {
        "acrobatics",
        "animal handling",
        "athletics",
        "history",
        "insight",
        "intimidation",
        "persuasion",
        "perception",
        "survival",
    }
)

FIGHTER: Final = CharacterClass(
    name="Fighter",
    hit_die=Dice(1, 10),
    saving_throws=frozenset({Ability.STRENGTH, Ability.CONSTITUTION}),
    weapon_training=(_SIMPLE, WeaponTraining(martial=True)),
    armour_training=frozenset(ArmourTraining),
    skills=SkillChoice(
        2,
        _FIGHTER_SKILLS,
    ),
    ability_score_improvement_levels=(4, 6, 8, 12, 14, 16),
    subclass_level=3,
    fighting_style_level=1,
    weapon_mastery_level=1,
    weapon_masteries=(3,) * 3 + (4,) * 6 + (5,) * 6 + (6,) * 5,
    subclasses={
        "Battle Master": "Battle Master",
        "Champion": "Champion",
        "Eldritch Knight": "Eldritch Knight",
        "Psi Warrior": "Psi Warrior",
    },
    additional_styles={"Champion": 7},
    subclass_skill_choices={"Battle Master": SkillChoice(1, _FIGHTER_SKILLS)},
    maneuvers={"Battle Master": (0,) * 2 + (3,) * 4 + (5,) * 3 + (7,) * 5 + (9,) * 6},
)
MANEUVERS: Final = frozenset(
    {
        "Ambush",
        "Bait and Switch",
        "Commander's Strike",
        "Commanding Presence",
        "Disarming Attack",
        "Distracting Strike",
        "Evasive Footwork",
        "Feinting Attack",
        "Goading Attack",
        "Lunging Attack",
        "Maneuvering Attack",
        "Menacing Attack",
        "Parry",
        "Precision Attack",
        "Pushing Attack",
        "Rally",
        "Riposte",
        "Sweeping Attack",
        "Tactical Assessment",
        "Trip Attack",
    }
)
BARBARIAN: Final = CharacterClass(
    name="Barbarian",
    hit_die=Dice(1, 12),
    saving_throws=frozenset({Ability.STRENGTH, Ability.CONSTITUTION}),
    weapon_training=(_SIMPLE, WeaponTraining(martial=True)),
    armour_training=frozenset(
        {ArmourTraining.LIGHT, ArmourTraining.MEDIUM, ArmourTraining.SHIELD}
    ),
    skills=SkillChoice(
        2,
        frozenset(
            {
                "animal handling",
                "athletics",
                "intimidation",
                "nature",
                "perception",
                "survival",
            }
        ),
    ),
    ability_score_improvement_levels=(4, 8, 12, 16),
    subclass_level=3,
    fighting_style_level=None,
    weapon_mastery_level=1,
    weapon_masteries=(2,) * 3 + (3,) * 6 + (4,) * 11,
    masters_ranged=False,
    subclasses={
        "Path of the Berserker": "Berserker",
        "Path of the Wild Heart": "Wild Heart",
        "Path of the World Tree": "World Tree",
        "Path of the Zealot": "Zealot",
    },
    extra_skill_level=3,
)
BARBARIAN_TABLE: Final = ClassTable(
    "Barbarian",
    MappingProxyType(
        {
            "Rages": (2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 6, 6, 6, 6),
            "Rage Damage": (2,) * 8 + (3,) * 7 + (4,) * 5,
            "Weapon Mastery": (2, 2, 2) + (3,) * 6 + (4,) * 11,
        }
    ),
    None,
)
ROGUE: Final = CharacterClass(
    name="Rogue",
    hit_die=Dice(1, 8),
    saving_throws=frozenset({Ability.DEXTERITY, Ability.INTELLIGENCE}),
    weapon_training=(
        _SIMPLE,
        WeaponTraining(
            martial=True,
            properties=frozenset({WeaponProperty.FINESSE, WeaponProperty.LIGHT}),
        ),
    ),
    armour_training=frozenset({ArmourTraining.LIGHT}),
    skills=SkillChoice(
        4,
        frozenset(
            {
                "acrobatics",
                "athletics",
                "deception",
                "insight",
                "intimidation",
                "investigation",
                "perception",
                "persuasion",
                "sleight of hand",
                "stealth",
            }
        ),
    ),
    ability_score_improvement_levels=(4, 8, 10, 12, 16),
    subclass_level=3,
    fighting_style_level=None,
    weapon_mastery_level=1,
    weapon_masteries=(2,) * 20,
    subclasses={
        "Arcane Trickster": "Arcane Trickster",
        "Assassin": "Assassin",
        "Soulknife": "Soulknife",
        "Thief": "Thief",
    },
    expertise=((1, SkillChoice(2, None)), (6, SkillChoice(2, None))),
)
SOLDIER: Final = Background(
    name="Soldier",
    abilities=frozenset({Ability.STRENGTH, Ability.DEXTERITY, Ability.CONSTITUTION}),
    increases=((2, 1), (1, 1, 1)),
    feat="Savage Attacker",
    feat_option=None,
    skills=frozenset({"athletics", "intimidation"}),
)
SAVAGE_ATTACKER: Final = Feat(
    name="Savage Attacker",
    category=FeatCategory.ORIGIN,
    prerequisites=(),
    repeatable=False,
)
ALERT: Final = Feat(
    name="Alert",
    category=FeatCategory.ORIGIN,
    prerequisites=(),
    repeatable=False,
)
GREAT_WEAPON_FIGHTING: Final = Feat(
    name="Great Weapon Fighting",
    category=FeatCategory.FIGHTING_STYLE,
    prerequisites=(),
    repeatable=False,
)
DEFENSE: Final = Feat(
    name="Defense",
    category=FeatCategory.FIGHTING_STYLE,
    prerequisites=(),
    repeatable=False,
)
GREAT_WEAPON_MASTER: Final = Feat(
    name="Great Weapon Master",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4, abilities=((Ability.STRENGTH, 13),)),),
    repeatable=False,
    increases=frozenset({Ability.STRENGTH}),
)
ABILITY_SCORE_IMPROVEMENT: Final = Feat(
    name="Ability Score Improvement",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4),),
    repeatable=True,
)
HEAVY_ARMOR_MASTER: Final = Feat(
    name="Heavy Armor Master",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4, armour_training=ArmourTraining.HEAVY),),
    repeatable=False,
    increases=frozenset({Ability.CONSTITUTION, Ability.STRENGTH}),
)
WAR_CASTER: Final = Feat(
    name="War Caster",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4, spellcasting=True),),
    repeatable=False,
    increases=frozenset({Ability.INTELLIGENCE, Ability.WISDOM, Ability.CHARISMA}),
)
WEAPON_MASTER: Final = Feat(
    name="Weapon Master",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4),),
    repeatable=False,
    increases=frozenset({Ability.STRENGTH, Ability.DEXTERITY}),
)
BLESSED_WARRIOR: Final = Feat(
    name="Blessed Warrior",
    category=FeatCategory.FIGHTING_STYLE,
    prerequisites=(),
    repeatable=False,
    class_name="Paladin",
)
LIGHTLY_ARMORED: Final = Feat(
    name="Lightly Armored",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4),),
    repeatable=False,
    armour_training=frozenset({ArmourTraining.LIGHT, ArmourTraining.SHIELD}),
    increases=frozenset({Ability.STRENGTH, Ability.DEXTERITY}),
)
MODERATELY_ARMORED: Final = Feat(
    name="Moderately Armored",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4, armour_training=ArmourTraining.LIGHT),),
    repeatable=False,
    armour_training=frozenset({ArmourTraining.MEDIUM}),
    increases=frozenset({Ability.STRENGTH, Ability.DEXTERITY}),
)
HEAVILY_ARMORED: Final = Feat(
    name="Heavily Armored",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4, armour_training=ArmourTraining.MEDIUM),),
    repeatable=False,
    armour_training=frozenset({ArmourTraining.HEAVY}),
    increases=frozenset({Ability.CONSTITUTION, Ability.STRENGTH}),
)
MARTIAL_WEAPON_TRAINING: Final = Feat(
    name="Martial Weapon Training",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4),),
    repeatable=False,
    weapon_training=(WeaponTraining(martial=True),),
    increases=frozenset({Ability.STRENGTH, Ability.DEXTERITY}),
)
TOUGH: Final = Feat(
    name="Tough",
    category=FeatCategory.ORIGIN,
    prerequisites=(),
    repeatable=False,
    hit_points_per_level=2,
)
SKILLED: Final = Feat(
    name="Skilled",
    category=FeatCategory.ORIGIN,
    prerequisites=(),
    repeatable=True,
    skills=SkillChoice(3, None),
)
SKILL_EXPERT: Final = Feat(
    name="Skill Expert",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4),),
    repeatable=False,
    increases=frozenset(Ability),
    skills=SkillChoice(1, None),
    expertise=True,
)
OBSERVANT: Final = Feat(
    name="Observant",
    category=FeatCategory.GENERAL,
    prerequisites=(
        Prerequisite(level=4, abilities=((Ability.INTELLIGENCE, 13),)),
        Prerequisite(level=4, abilities=((Ability.WISDOM, 13),)),
    ),
    repeatable=False,
    increases=frozenset({Ability.INTELLIGENCE, Ability.WISDOM}),
    skills=SkillChoice(1, frozenset({"insight", "investigation", "perception"})),
    deepens=True,
)
KEEN_MIND: Final = Feat(
    name="Keen Mind",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4, abilities=((Ability.INTELLIGENCE, 13),)),),
    repeatable=False,
    increases=frozenset({Ability.INTELLIGENCE}),
    skills=SkillChoice(
        1, frozenset({"arcana", "history", "investigation", "nature", "religion"})
    ),
    deepens=True,
)
RESILIENT: Final = Feat(
    name="Resilient",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4),),
    repeatable=False,
    increases=frozenset(Ability),
    saving_throw=True,
)
MEDIUM_ARMOR_MASTER: Final = Feat(
    name="Medium Armor Master",
    category=FeatCategory.GENERAL,
    prerequisites=(Prerequisite(level=4, armour_training=ArmourTraining.MEDIUM),),
    repeatable=False,
    increases=frozenset({Ability.STRENGTH, Ability.DEXTERITY}),
    medium_dexterity_cap=3,
)
HUMAN: Final = Species(
    name="Human",
    sizes=frozenset({Size.SMALL, Size.MEDIUM}),
    speed_ft=30,
    darkvision_ft=0,
    traits=(),
    skills=SkillChoice(1, None),
    origin_feat=True,
)
GOLIATH: Final = Species(
    name="Goliath",
    sizes=frozenset({Size.MEDIUM}),
    speed_ft=35,
    darkvision_ft=0,
    traits=(),
    lineages=(
        "Cloud Giant",
        "Fire Giant",
        "Frost Giant",
        "Hill Giant",
        "Stone Giant",
        "Storm Giant",
    ),
)
DRAGONBORN: Final = Species(
    name="Dragonborn",
    sizes=frozenset({Size.MEDIUM}),
    speed_ft=30,
    darkvision_ft=60,
    traits=(),
    lineages=(
        "Black",
        "Blue",
        "Brass",
        "Bronze",
        "Copper",
        "Gold",
        "Green",
        "Red",
        "Silver",
        "White",
    ),
)
DWARF: Final = Species(
    name="Dwarf",
    sizes=frozenset({Size.MEDIUM}),
    speed_ft=30,
    darkvision_ft=120,
    traits=(),
    hit_points_per_level=1,
)
ELF: Final = Species(
    name="Elf",
    sizes=frozenset({Size.MEDIUM}),
    speed_ft=30,
    darkvision_ft=60,
    traits=(),
    lineages=("Drow", "High Elf", "Wood Elf"),
    lineage_speeds={"Wood Elf": 35},
    skills=SkillChoice(1, frozenset({"insight", "perception", "survival"})),
)
