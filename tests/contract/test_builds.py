"""The build schema, the `Character` Builder, and the engine reading what a
build says it is proficient in (`docs/decisions.md` § w2f).

Every record is a fixture bound to its imported entry by a `content` test.
"""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.apl.apl import BEST_SCORED
from dndsim.apl.expr import AplLoadError
from dndsim.builds.loader import (
    DEFAULT_APL,
    Build,
    Catalogue,
    arm_character,
    load_build,
    load_party,
    parse_build,
)
from dndsim.core.dice import Dice
from dndsim.core.errors import EngineAssemblyError
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.character import BuildError, Character, CharacterBuilder
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock
from dndsim.engine.attack import resolve_attack
from dndsim.engine.dying import stabilize
from dndsim.engine.saves import save_bonus
from dndsim.engine.world import World
from dndsim.rules.enums import Ability, CreatureType, Outcome, Size
from origin_fixtures import (
    ABILITY_SCORE_IMPROVEMENT,
    ALERT,
    BARBARIAN,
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
    LIGHTLY_ARMORED,
    MANEUVERS,
    MARTIAL_WEAPON_TRAINING,
    MODERATELY_ARMORED,
    ROGUE,
    SAVAGE_ATTACKER,
    SOLDIER,
    WAR_CASTER,
    WEAPON_MASTER,
)
from weapon_fixtures import (
    BREASTPLATE,
    CHAIN_MAIL,
    DAGGER,
    GREATSWORD,
    HALBERD,
    HAND_CROSSBOW,
    HANDAXE,
    LEATHER_ARMOR,
    LONGBOW,
    LONGSWORD,
    MAUL,
    PLATE_ARMOR,
    RAPIER,
    SHORTSWORD,
)

BUILDS = Path(__file__).parents[2] / "builds"

CATALOGUE = Catalogue(
    classes={c.name: c for c in (FIGHTER, ROGUE)},
    species={s.name: s for s in (DRAGONBORN, DWARF, ELF, GOLIATH, HUMAN)},
    backgrounds={SOLDIER.name: SOLDIER},
    feats={
        f.name: f
        for f in (
            ABILITY_SCORE_IMPROVEMENT,
            ALERT,
            BLESSED_WARRIOR,
            DEFENSE,
            GREAT_WEAPON_FIGHTING,
            GREAT_WEAPON_MASTER,
            HEAVY_ARMOR_MASTER,
            HEAVILY_ARMORED,
            LIGHTLY_ARMORED,
            MARTIAL_WEAPON_TRAINING,
            MODERATELY_ARMORED,
            SAVAGE_ATTACKER,
            WAR_CASTER,
            WEAPON_MASTER,
        )
    },
    weapons={
        w.name: w
        for w in (
            DAGGER,
            GREATSWORD,
            HAND_CROSSBOW,
            HANDAXE,
            HALBERD,
            LONGBOW,
            LONGSWORD,
            MAUL,
            RAPIER,
            SHORTSWORD,
        )
    },
    armour={a.name: a for a in (BREASTPLATE, CHAIN_MAIL, LEATHER_ARMOR, PLATE_ARMOR)},
    ammunition=frozenset({"Arrow", "Bolt"}),
    maneuvers=MANEUVERS,
)


def spec(**changes: Any) -> dict[str, Any]:
    """The level 5 fighter in `builds/`, with `changes` written over it; a
    change of `None` deletes the key."""
    written = yaml.safe_load((BUILDS / "fighter_gwm_l5.yaml").read_text())
    for key, value in changes.items():
        if value is None:
            written.pop(key, None)
        else:
            written[key] = value
    return dict(written)


def load(written: dict[str, Any]) -> Build:
    return load_build(parse_build(yaml.safe_dump(written)), CATALOGUE)


def fighter(**changes: Any) -> Character:
    return load(spec(**changes)).character(Cell(0, 0))


def refused(written: dict[str, Any], *fragments: str) -> None:
    with pytest.raises(BuildError) as raised:
        load(written)
    for fragment in fragments:
        assert fragment in str(raised.value)


def of(species: str) -> dict[str, Any]:
    """The changes that make a build of one size a `species`, its own choices
    left to make."""
    return {
        "species": species,
        "size": None,
        "species_skill": None,
        "origin_feat": None,
    }


GOLIATH_CHOICES = {**of("Goliath"), "lineage": "Stone Giant"}

ROGUE_L3: dict[str, Any] = yaml.safe_load((BUILDS / "rogue_l3.yaml").read_text())


def rogue(**changes: Any) -> Character:
    written = {**ROGUE_L3, **changes}
    return load(written).character(Cell(1, 0))


# -- the example build: every number derived ---------------------------------


def test_the_example_fighter_falls_out_of_its_choices() -> None:
    """Strength 15 + 2 (Soldier) + 1 (Great Weapon Master) = 18; Constitution
    14 + 1 = 15, so +2.
    Hit points: 10 + 2 at level 1, then 4 levels of (6 + 2) = 44.
    AC: Chain Mail's 16, no Dexterity. Speed: Human 30, Strength 18 >= 13."""
    character = fighter()
    assert character.stats.abilities[Ability.STRENGTH] == 18
    assert character.stats.abilities[Ability.CONSTITUTION] == 15
    assert character.max_hp == 44
    assert character.armour_class == 16
    assert character.speed_ft == 30
    assert character.size is Size.MEDIUM
    assert character.proficiency_bonus == 3
    assert character.player_character
    assert character.feats == (
        "Savage Attacker",
        "Alert",
        "Great Weapon Fighting",
        "Great Weapon Master",
    )
    assert character.stats.saving_throws == FIGHTER.saving_throws
    assert character.stats.skills == {
        "athletics",
        "insight",
        "intimidation",
        "perception",
        "survival",
    }
    assert character.subclass == "Champion"


def test_the_example_rogue_takes_the_default_policy() -> None:
    """Dexterity 15 + 2 = 17, +3; Leather Armor 11 + 3 = 14. Hit points:
    8 + 2, then 2 levels of (5 + 2) = 24."""
    build = load(dict(ROGUE_L3))
    character = build.character(Cell(0, 0))
    assert (character.armour_class, character.max_hp) == (14, 24)
    assert character.size is Size.SMALL
    assert build.apl == DEFAULT_APL
    assert [entry.action for entry in build.apl.entries] == [BEST_SCORED]


@pytest.mark.parametrize("written", [spec(), spec(**GOLIATH_CHOICES)])
def test_a_character_is_a_humanoid(written: dict[str, Any]) -> None:
    character = load(written).character(Cell(0, 0))
    assert character.creature_type is CreatureType.HUMANOID


def test_each_character_is_a_fresh_creature() -> None:
    build = load(spec())
    one, two = build.character(Cell(0, 0)), build.character(Cell(1, 0))
    assert one is not two
    assert one.dispatcher is not two.dispatcher


def test_the_party_loads_its_members_and_compiles_its_retreat() -> None:
    party = load_party(BUILDS / "party.yaml", CATALOGUE)
    assert [m.spec.name for m in party.members] == ["Fighter (GWM)", "Rogue"]
    assert party.retreat_when is not None
    assert party.retreat_when.reads == frozenset({"allies.down"})


def test_a_retreat_condition_that_does_not_compile_fails_at_load(
    tmp_path: Path,
) -> None:
    (tmp_path / "party.yaml").write_text("members: []\nretreat_when: 'allies.dwn'\n")
    with pytest.raises(AplLoadError):
        load_party(tmp_path / "party.yaml", CATALOGUE)


# -- unknown names -----------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "fragments"),
    [
        ({"class": "Figher"}, ("unknown class 'Figher'", "'Fighter'")),
        ({"subclass": "Champoin"}, ("unknown subclass", "'Champion'")),
        ({"fighting_style": "Great Weapon Fightin"}, ("'Great Weapon Fighting'",)),
        (
            {"feats": [{"level": 4, "feat": "Great Weapon Mastr"}]},
            ("unknown feat", "'Great Weapon Master'"),
        ),
        ({"species": "Humna"}, ("unknown species", "'Human'")),
        ({"background": "Soldeir"}, ("unknown background", "'Soldier'")),
        ({"equipment": {"weapon": "Greatsord"}}, ("'Greatsword'",)),
        ({"equipment": {"armour": "Chainmail"}}, ("'Chain Mail'",)),
        ({"background_increases": {"strenght": 2, "constitution": 1}}, ("'strength'",)),
        ({"size": "medum"}, ("'medium'",)),
    ],
)
def test_an_unknown_name_fails_with_suggestions(
    changes: dict[str, Any], fragments: tuple[str, ...]
) -> None:
    refused(spec(**changes), *fragments)


def test_an_unknown_key_fails_at_load() -> None:
    refused(spec(feets=[]), "feets")


def test_an_unknown_apl_action_fails_at_load() -> None:
    with pytest.raises(AplLoadError):
        load(spec(apl=[{"action": "rage"}]))


# -- origin ------------------------------------------------------------------


def test_a_species_of_two_sizes_needs_one_chosen() -> None:
    refused(spec(size=None), "chooses its size")


def test_a_species_of_one_size_takes_it_and_its_speed() -> None:
    character = fighter(**GOLIATH_CHOICES)
    assert (character.size, character.speed_ft) == (Size.MEDIUM, 35)


def test_a_wood_elf_walks_at_35_feet_and_no_other_elf() -> None:
    """XPHB 189: "Your Speed increases to 35 feet"."""
    elf = {**of("Elf"), "species_skill": "insight"}
    assert fighter(**{**elf, "lineage": "Wood Elf"}).speed_ft == 35
    assert fighter(**{**elf, "lineage": "Drow"}).speed_ft == 30


def test_a_dwarf_has_a_hit_point_more_for_each_level() -> None:
    """XPHB 188: "increases by 1, and it increases by 1 again whenever you gain a
    level". Level 5: the Human's 44 + 5 = 49."""
    assert fighter(**of("Dwarf")).max_hp == 49


def test_a_species_skill_is_one_more_proficiency() -> None:
    elf = {**of("Elf"), "lineage": "High Elf", "species_skill": "insight"}
    assert "insight" in fighter(**elf).stats.skills


@pytest.mark.parametrize(
    ("changes", "fragment"),
    [
        ({"species_skill": None}, "a Human chooses a skill"),
        ({"species_skill": "insigt"}, "did you mean 'insight'"),
        ({"species_skill": "athletics"}, "already proficient in athletics"),
        ({"species_skill": "survival"}, "already proficient in survival"),
        ({"origin_feat": None}, "a Human chooses an Origin feat"),
        ({"origin_feat": "Alrt"}, "did you mean 'Alert'"),
        ({"origin_feat": "Great Weapon Master"}, "is not an Origin feat"),
        ({"origin_feat": "Savage Attacker"}, "taken twice and is not repeatable"),
        ({"lineage": "Drow"}, "unknown lineage 'Drow'"),
        (of("Goliath"), "a Goliath chooses its lineage"),
        ({**of("Goliath"), "lineage": "Fire Gaint"}, "did you mean 'Fire Giant'"),
        ({**of("Dwarf"), "origin_feat": "Alert"}, "a Dwarf chooses no Origin feat"),
        ({**of("Dwarf"), "species_skill": "insight"}, "a Dwarf chooses no skill"),
        (
            {**of("Elf"), "lineage": "Drow", "species_skill": "history"},
            "a Elf chooses from ['insight', 'perception', 'survival']",
        ),
    ],
)
def test_the_choices_of_a_species_are_checked(
    changes: dict[str, Any], fragment: str
) -> None:
    refused(spec(**changes), fragment)


@pytest.mark.parametrize(
    ("increases", "fragment"),
    [
        ({"strength": 2, "wisdom": 1}, "not ['wis']"),
        ({"strength": 2, "constitution": 2}, "not (2, 2)"),
        ({"strength": 3}, "not (3,)"),
    ],
)
def test_background_increases_follow_its_abilities_and_patterns(
    increases: dict[str, int], fragment: str
) -> None:
    refused(spec(background_increases=increases), fragment)


def test_background_increases_may_be_one_one_one() -> None:
    """Strength 15 + 1 + 1 (Great Weapon Master) = 17."""
    character = fighter(
        background_increases={"strength": 1, "dexterity": 1, "constitution": 1}
    )
    assert character.stats.abilities[Ability.STRENGTH] == 17


@pytest.mark.parametrize(
    ("skills", "fragment"),
    [
        (["perception"], "chooses 2 different skills"),
        (["perception", "perception"], "chooses 2 different skills"),
        (["perception", "stealth"], "cannot choose ['stealth']"),
        (["perception", "athletics"], "already grants ['athletics']"),
        (["perception", "perceptoin"], "did you mean 'perception'"),
    ],
)
def test_class_skills_are_checked(skills: list[str], fragment: str) -> None:
    refused(spec(skills=skills), fragment)


def test_a_score_off_the_creation_range_is_refused() -> None:
    abilities = {**spec()["abilities"], "strength": 19}
    refused(spec(abilities=abilities), "3-18")


# -- what the levels owe -----------------------------------------------------


def test_a_subclass_is_owed_at_its_level_and_refused_before() -> None:
    refused(spec(subclass=None), "has a subclass")
    refused(spec(level=2, feats=[], subclass="Champion"), "at level 3")


def test_a_fighting_style_is_owed_and_must_be_one() -> None:
    refused(spec(fighting_style=None), "has a Fighting Style")
    refused(spec(fighting_style="Savage Attacker"), "not a Fighting Style feat")
    refused(spec(fighting_style="Blessed Warrior"), "a Paladin's Fighting Style")


def champion_l7(**changes: Any) -> dict[str, Any]:
    asi = {
        "level": 6,
        "feat": "Ability Score Improvement",
        "increases": {"strength": 2},
    }
    return spec(level=7, feats=[*spec()["feats"], asi], **changes)


def test_a_champion_has_another_fighting_style_from_level_7() -> None:
    """XPHB 96: "another Fighting Style feat of your choice"."""
    character = load(champion_l7(additional_fighting_style="Defense")).character(
        Cell(0, 0)
    )
    assert character.feats[:4] == (
        "Savage Attacker",
        "Alert",
        "Great Weapon Fighting",
        "Defense",
    )
    refused(champion_l7(), "has an additional Fighting Style")


@pytest.mark.parametrize(
    ("written", "fragment"),
    [
        (spec(additional_fighting_style="Defense"), "level 5 Champion has no"),
        (
            champion_l7(subclass="Psi Warrior", additional_fighting_style="Defense"),
            "level 7 Psi Warrior has no",
        ),
        (
            champion_l7(additional_fighting_style="Savage Attacker"),
            "not a Fighting Style feat",
        ),
        (
            champion_l7(additional_fighting_style="Blessed Warrior"),
            "a Paladin's Fighting Style",
        ),
        (
            champion_l7(additional_fighting_style="Great Weapon Fighting"),
            "taken twice",
        ),
        (champion_l7(additional_fighting_style="Defence"), "'Defense'"),
    ],
)
def test_the_additional_fighting_style_is_checked(
    written: dict[str, Any], fragment: str
) -> None:
    refused(written, fragment)


THREE = ["Trip Attack", "Commander's Strike", "Riposte"]


def battle_master(maneuvers: list[str] | None, **changes: Any) -> dict[str, Any]:
    """The level 5 fighter as a Battle Master, which knows three."""
    written = {"subclass_skill": "history", **changes}
    return spec(subclass="Battle Master", maneuvers=maneuvers, **written)


def test_a_battle_master_is_proficient_in_one_more_skill() -> None:
    """XPHB 93: "one skill of your choice from the skills available to Fighters at
    level 1"."""
    character = load(battle_master(THREE)).character(Cell(0, 0))
    assert "history" in character.stats.skills


@pytest.mark.parametrize(
    ("written", "fragment"),
    [
        (battle_master(THREE, subclass_skill=None), "a Battle Master chooses a skill"),
        (battle_master(THREE, subclass_skill="stealth"), "a Battle Master chooses"),
        (battle_master(THREE, subclass_skill="insight"), "already proficient"),
        (spec(subclass_skill="history"), "a Champion chooses no skill"),
    ],
)
def test_the_subclass_skill_is_checked(written: dict[str, Any], fragment: str) -> None:
    refused(written, fragment)


def test_a_subclass_teaches_its_skills_from_its_level() -> None:
    """As Implements of Mercy does: "proficiency in the Insight and Medicine
    skills", whatever the character has of the two already."""
    taught = replace(
        FIGHTER, subclass_skills={"Champion": frozenset({"insight", "medicine"})}
    )
    catalogue = replace(CATALOGUE, classes={"Fighter": taught})
    written = spec(skills=["insight", "survival"], species_skill="perception")
    build = load_build(parse_build(yaml.safe_dump(written)), catalogue)
    skills = build.character(Cell(0, 0)).stats.skills
    assert {"insight", "medicine"} <= skills


def test_a_battle_master_attaches_the_maneuvers_it_knows() -> None:
    """XPHB 93: "You learn three maneuvers of your choice"."""
    features = ["fighter.battle_master.combat_superiority"]
    features += ["maneuver.trip_attack", "maneuver.commanders_strike"]
    build = load(battle_master(THREE, features=features))
    assert [feature.ID for feature in build.features] == features


@pytest.mark.parametrize(
    ("written", "fragment"),
    [
        (battle_master(None), "level 5 Battle Master names its maneuvers"),
        (battle_master(THREE[:2]), "knows 3 different maneuvers"),
        (battle_master([*THREE[:2], THREE[0]]), "knows 3 different maneuvers"),
        (battle_master([*THREE, "Parry"]), "knows 3 different maneuvers"),
        (battle_master([*THREE[:2], "Trip Atack"]), "'Trip Attack'"),
        (battle_master([*THREE[:2], "Mortal Strike"]), "unknown maneuver"),
        (spec(maneuvers=THREE), "level 5 Champion knows 0"),
        (
            battle_master(THREE, features=["maneuver.parry"]),
            "'maneuver.parry' is of a maneuver Fighter (GWM) does not have",
        ),
    ],
)
def test_the_maneuvers_are_checked(written: dict[str, Any], fragment: str) -> None:
    refused(written, fragment)


# "You learn two additional maneuvers of your choice when you reach Fighter levels
# 7, 10, and 15": 3 at levels 3 to 6, 5 at 7 to 9, 7 from 10.
@pytest.mark.parametrize(("level", "known"), [(3, 3), (6, 3), (7, 5), (9, 5), (10, 7)])
def test_a_battle_master_learns_two_more_at_levels_7_and_10(
    level: int, known: int
) -> None:
    builder = CharacterBuilder("Gareth", FIGHTER, level, dict.fromkeys(Ability, 10))
    builder.subclass("Battle Master")
    names = sorted(MANEUVERS)
    builder.maneuvers(names[:known])
    with pytest.raises(BuildError, match=f"knows {known} different"):
        builder.maneuvers(names[: known + 1])


def test_weapon_mastery_is_owed_and_checked() -> None:
    refused(spec(weapon_mastery=None), "names its masteries")
    refused(spec(weapon_mastery=["Maul", "Maul"]), "different weapons")
    refused({**ROGUE_L3, "weapon_mastery": ["Greatsword", "Dagger"]}, "not proficient")


@pytest.mark.parametrize(
    ("character", "named", "owed"),
    [
        # Fighter Features, Weapon Mastery column: 3 at level 1 and 4 at level 4.
        (spec(), ["Maul", "Longbow", "Dagger"], 4),
        (spec(level=3, feats=[]), ["Maul", "Longbow", "Dagger", "Rapier"], 3),
        # XPHB 128: "two kinds of weapons of your choice".
        (ROGUE_L3, ["Dagger"], 2),
        (ROGUE_L3, ["Dagger", "Rapier", "Shortsword"], 2),
    ],
)
def test_weapon_mastery_names_as_many_weapons_as_the_class_masters(
    character: dict[str, Any], named: list[str], owed: int
) -> None:
    refused({**character, "weapon_mastery": named}, f"masters {owed} kinds")


def test_the_stat_block_names_the_weapons_mastered() -> None:
    assert rogue().stats.mastered_weapons == {"Rapier", "Dagger"}


def test_a_barbarian_masters_no_ranged_weapon() -> None:
    """XPHB 52: "two kinds of Simple or Martial Melee weapons"."""
    builder = CharacterBuilder("Barbarian", BARBARIAN, 1, dict.fromkeys(Ability, 10))
    with pytest.raises(BuildError, match="Melee weapons, not a Longbow"):
        builder.masteries([GREATSWORD, LONGBOW])


def test_a_feat_is_owed_at_every_ability_score_improvement_level() -> None:
    refused(spec(feats=[]), "takes a feat at [4]")
    refused(spec(feats=[{"level": 3, "feat": "Ability Score Improvement"}]), "not 3")


def test_the_ability_score_improvement_feat_takes_its_increases() -> None:
    """Strength 17 + 2 = 19, and +1/+1 is the other pattern."""
    asi = {"level": 4, "feat": "Ability Score Improvement"}
    character = fighter(feats=[{**asi, "increases": {"strength": 2}}])
    assert character.stats.abilities[Ability.STRENGTH] == 19
    character = fighter(feats=[{**asi, "increases": {"strength": 1, "wisdom": 1}}])
    assert character.stats.abilities[Ability.WISDOM] == 13
    refused(spec(feats=[{**asi, "increases": {"strength": 3}}]), "by 2 or two")
    refused(spec(feats=[asi]), "by 2 or two")


def test_no_score_is_raised_above_twenty() -> None:
    """15 + 2 (Soldier) + 2 = 19 is allowed; 18 + 2 + 2 = 22 is not."""
    abilities = {**spec()["abilities"], "strength": 18}
    asi = {
        "level": 4,
        "feat": "Ability Score Improvement",
        "increases": {"strength": 2},
    }
    refused(spec(abilities=abilities, feats=[asi]), "above 20")


def test_a_feat_prerequisite_is_checked_at_the_level_it_is_taken() -> None:
    """Strength 11 + 1 (Soldier) = 12 < 13."""
    abilities = {**spec()["abilities"], "strength": 11}
    increases = {"strength": 1, "dexterity": 1, "constitution": 1}
    refused(
        spec(abilities=abilities, background_increases=increases),
        "Great Weapon Master's prerequisite",
    )


def test_armour_training_prerequisite() -> None:
    feats = [{"level": 4, "feat": "Heavy Armor Master", "increases": {"strength": 1}}]
    assert "Heavy Armor Master" in fighter(feats=feats).feats
    rogue_feats = {**ROGUE_L3, "level": 4, "feats": feats}
    refused(rogue_feats, "Heavy Armor Master's prerequisite")


def test_a_spellcasting_prerequisite_waits_on_w5a() -> None:
    refused(spec(feats=[{"level": 4, "feat": "War Caster"}]), "cannot be checked yet")


def test_a_feat_is_not_taken_twice_unless_repeatable() -> None:
    twice = [
        {"level": 4, "feat": "Great Weapon Master"},
        {"level": 6, "feat": "Great Weapon Master"},
    ]
    refused(spec(level=6, feats=twice), "not repeatable")
    refused(
        spec(feats=[{"level": 4, "feat": "Savage Attacker"}]),
        "Savage Attacker is taken twice",
    )


def test_a_fighting_style_is_not_taken_again_in_either_order() -> None:
    """Great Weapon Fighting as the style and again at 4, either way round."""
    again = [{"level": 4, "feat": "Great Weapon Fighting"}]
    refused(spec(feats=again), "taken twice and is not repeatable")
    builder = CharacterBuilder("f", FIGHTER, 4, dict.fromkeys(Ability, 13))
    builder.species(HUMAN, Size.MEDIUM)
    builder.background(SOLDIER, {Ability.STRENGTH: 2, Ability.CONSTITUTION: 1})
    builder.skills(["perception", "survival"])
    builder.species_skill("insight").origin_feat(ALERT)
    builder.subclass("Champion").masteries([GREATSWORD, MAUL, LONGBOW, DAGGER])
    builder.feat(4, GREAT_WEAPON_FIGHTING).fighting_style(GREAT_WEAPON_FIGHTING)
    with pytest.raises(BuildError, match="taken twice"):
        builder.build(Cell(0, 0))


def test_a_feat_that_names_one_ability_raises_it_with_or_without_a_choice() -> None:
    """Strength 15 + 2 (Soldier) + 1 = 18."""
    gwm = {"level": 4, "feat": "Great Weapon Master"}
    for choice in ({}, {"increases": {"strength": 1}}):
        character = fighter(feats=[{**gwm, **choice}])
        assert character.stats.abilities[Ability.STRENGTH] == 18
    refused(spec(feats=[{**gwm, "increases": {"dexterity": 1}}]), "one of ['str'] by 1")


def test_a_feat_that_offers_several_abilities_raises_the_one_chosen() -> None:
    """Constitution 14 + 1 (Soldier) + 1 = 16, and Strength stays 17."""
    master = {"level": 4, "feat": "Heavy Armor Master"}
    character = fighter(feats=[{**master, "increases": {"constitution": 1}}])
    assert character.stats.abilities[Ability.CONSTITUTION] == 16
    assert character.stats.abilities[Ability.STRENGTH] == 17


@pytest.mark.parametrize(
    "increases",
    [
        None,
        {},
        {"dexterity": 1},
        {"strength": 2},
        {"strength": 1, "constitution": 1},
    ],
)
def test_a_feats_choice_is_one_of_its_abilities_by_one(
    increases: dict[str, int] | None,
) -> None:
    master = {"level": 4, "feat": "Heavy Armor Master", "increases": increases}
    refused(spec(feats=[master]), "increases one of ['con', 'str'] by 1")


def test_a_feat_that_raises_nothing_takes_no_choice() -> None:
    feat = {"level": 4, "feat": "Blessed Warrior", "increases": {"strength": 1}}
    refused(spec(feats=[feat]), "Blessed Warrior")
    builder = CharacterBuilder("f", FIGHTER, 4, dict.fromkeys(Ability, 13))
    with pytest.raises(BuildError, match="increases no ability score"):
        builder.feat(4, GREAT_WEAPON_FIGHTING, {Ability.STRENGTH: 1})


def test_a_feats_own_increase_stops_at_its_maximum() -> None:
    """XPHB "Great Weapon Master": "Increase your Strength score by 1, to a
    maximum of 20", so 18 + 2 (Soldier) stays 20. An Epic Boon's is 30."""
    abilities = {**spec()["abilities"], "strength": 18}
    assert fighter(abilities=abilities).stats.abilities[Ability.STRENGTH] == 20
    boon = replace(GREAT_WEAPON_MASTER, name="Boon", maximum=30)
    catalogue = replace(CATALOGUE, feats={**CATALOGUE.feats, "Boon": boon})
    written = spec(abilities=abilities, feats=[{"level": 4, "feat": "Boon"}])
    build = load_build(parse_build(yaml.safe_dump(written)), catalogue)
    raised = build.character(Cell(0, 0))
    assert raised.stats.abilities[Ability.STRENGTH] == 21


def test_weapon_master_masters_a_weapon_beside_the_classs() -> None:
    master = {
        "level": 4,
        "feat": "Weapon Master",
        "increases": {"strength": 1},
        "weapon_mastery": "Dagger",
    }
    assert fighter(feats=[master]).stats.mastered_weapons == {
        "Greatsword",
        "Maul",
        "Longbow",
        "Halberd",
        "Dagger",
    }
    refused(
        spec(feats=[{**master, "weapon_mastery": None}]), "names the weapon it masters"
    )
    refused(
        {**ROGUE_L3, "level": 4, "feats": [{**master, "weapon_mastery": "Maul"}]},
        "not proficient with Maul",
    )
    refused(spec(feats=[{**master, "feat": "Heavy Armor Master"}]), "masters no weapon")


def test_weapon_master_gives_a_mastery_to_a_class_that_has_none() -> None:
    untaught = replace(FIGHTER, weapon_mastery_level=None, weapon_masteries=())
    catalogue = replace(CATALOGUE, classes={"Fighter": untaught})
    master = {
        "level": 4,
        "feat": "Weapon Master",
        "increases": {"dexterity": 1},
        "weapon_mastery": "Longbow",
    }
    written = spec(weapon_mastery=None, feats=[master])
    build = load_build(parse_build(yaml.safe_dump(written)), catalogue)
    assert build.character(Cell(0, 0)).stats.mastered_weapons == {"Longbow"}


# -- equipment ---------------------------------------------------------------


def test_heavy_armour_below_its_strength_costs_ten_feet() -> None:
    """Plate Armor needs Strength 15: 12 + 2 + 1 (Great Weapon Master) =
    15 walks at 30, 12 + 2 = 14 at 20."""
    plate = {"weapon": "Greatsword", "armour": "Plate Armor"}
    weak = {**spec()["abilities"], "strength": 12}
    assert fighter(equipment=plate, abilities=weak).speed_ft == 30
    asi = {"level": 4, "feat": "Ability Score Improvement"}
    asi_feats = [{**asi, "increases": {"wisdom": 2}}]
    slow = fighter(equipment=plate, abilities=weak, feats=asi_feats)
    assert (slow.speed_ft, slow.armour_class) == (20, 18)


def test_medium_armour_caps_dexterity() -> None:
    """Breastplate 14 + Dexterity 13's +1."""
    kit = {"weapon": "Greatsword", "armour": "Breastplate"}
    assert fighter(equipment=kit).armour_class == 15


def test_a_versatile_weapon_in_two_hands_rolls_its_two_handed_die() -> None:
    one = fighter(equipment={"weapon": "Longsword", "shield": True})
    two = fighter(equipment={"weapon": "Longsword", "two_handed": True})
    assert one.weapon is not None and one.weapon.damage == Dice(1, 8)
    assert two.weapon is not None and two.weapon.damage == Dice(1, 10)
    assert (one.armour_class, two.armour_class) == (13, 11)


@pytest.mark.parametrize(
    ("kit", "fragment"),
    [
        ({"weapon": "Greatsword", "shield": True}, "Shield leaves one hand"),
        ({"weapon": "Longsword", "two_handed": True, "shield": True}, "one hand"),
        ({"weapon": "Rapier", "two_handed": True}, "not held in two hands"),
        ({"two_handed": True}, "nothing is held"),
    ],
)
def test_hands_are_counted(kit: dict[str, Any], fragment: str) -> None:
    refused(spec(equipment=kit), fragment)


# --- what a build carries (debts #68, #69, #74) -------------------------------


def test_a_build_holds_a_weapon_in_each_hand_and_carries_more_beside() -> None:
    kit = {
        "weapon": "Longbow",
        "carried": {"Longsword": 1, "Arrow": 20, "Handaxe": 2},
        "armour": "Chain Mail",
    }
    archer = fighter(equipment=kit)
    assert (archer.weapon, archer.off_hand) == (LONGBOW, None)
    assert dict(archer.stowed) == {LONGSWORD: 1, HANDAXE: 2}
    assert archer.ammunition("Arrow") == 20
    dual = fighter(equipment={"weapon": "Shortsword", "off_hand": "Dagger"})
    assert dual.held == (SHORTSWORD, DAGGER)


@pytest.mark.parametrize(
    ("kit", "fragment"),
    [
        ({"weapon": "Greatsword", "off_hand": "Dagger"}, "no hand is left"),
        ({"weapon": "Rapier", "shield": True, "off_hand": "Dagger"}, "no hand"),
        ({"weapon": "Dagger", "off_hand": "Maul"}, "held in two hands"),
        ({"weapon": "Dagger", "carried": {"Arrow": 0}}, "carries none"),
    ],
)
def test_a_second_weapon_needs_a_hand(kit: dict[str, Any], fragment: str) -> None:
    refused(spec(equipment=kit), fragment)


def test_a_carried_name_is_a_weapon_or_ammunition_with_suggestions() -> None:
    refused(spec(equipment={"carried": {"Arrows": 20}}), "unknown item", "Arrow")


def test_an_apl_names_only_a_weapon_the_build_carries() -> None:
    rows = [{"action": "attack", "with": {"weapon": "Longsword"}}]
    kit = {"weapon": "Greatsword", "carried": {"Longsword": 1}}
    assert load(spec(equipment=kit, apl=rows)).apl.weapons == {"Longsword"}
    with pytest.raises(AplLoadError, match="neither holds nor carries"):
        load(spec(apl=rows))


def test_untrained_armour_and_shields_are_refused() -> None:
    refused({**ROGUE_L3, "equipment": {"armour": "Chain Mail"}}, "not trained")
    refused({**ROGUE_L3, "equipment": {"shield": True}}, "Shields")


def test_a_feats_armour_training_counts_for_armour_and_later_feats() -> None:
    """A Rogue is trained with Light armour only. Moderately Armored at 4
    lets it wear a Breastplate (14 + Dexterity 17's +2 cap) and meets
    Heavily Armored's Medium prerequisite at 8."""
    breastplate = {"weapon": "Rapier", "armour": "Breastplate"}
    refused({**ROGUE_L3, "equipment": breastplate}, "not trained with Breastplate")
    moderately = {
        "level": 4,
        "feat": "Moderately Armored",
        "increases": {"strength": 1},
    }
    character = rogue(level=4, feats=[moderately], equipment=breastplate)
    assert character.armour_class == 16
    heavily = {"level": 8, "feat": "Heavily Armored", "increases": {"strength": 1}}
    plated = rogue(
        level=8,
        feats=[moderately, heavily],
        equipment={"weapon": "Rapier", "armour": "Chain Mail"},
    )
    assert plated.armour_class == 16
    refused(
        {**ROGUE_L3, "level": 4, "feats": [{**heavily, "level": 4}]},
        "Heavily Armored's prerequisite",
    )


def test_lightly_armored_grants_shields() -> None:
    lightly = {"level": 4, "feat": "Lightly Armored", "increases": {"strength": 1}}
    kit = {"weapon": "Rapier", "armour": "Leather Armor", "shield": True}
    assert rogue(level=4, feats=[lightly], equipment=kit).armour_class == 16


def test_a_feats_weapon_training_counts_for_proficiency_and_mastery() -> None:
    training = {
        "level": 4,
        "feat": "Martial Weapon Training",
        "increases": {"strength": 1},
    }
    character = rogue(
        level=4,
        feats=[training],
        weapon_mastery=["Greatsword", "Dagger"],
        equipment={"weapon": "Greatsword"},
    )
    assert character.stats.trained_weapons is not None
    assert "Greatsword" in character.stats.trained_weapons


# -- the engine reads what the build says ------------------------------------


def test_the_proficiency_bonus_is_added_only_with_a_trained_weapon() -> None:
    """Against the fighter's AC 16, a natural 15 with a Greatsword: the
    untrained rogue adds Strength 8's -1 only, 14, a miss; with the bonus
    it would be 16, a hit. Two d20s, the sword being Heavy.
    With its Rapier: 11 + Dexterity 3 + 2 = 16."""
    target = fighter()
    clumsy = rogue(equipment={"weapon": "Greatsword"})
    assert GREATSWORD.name not in (clumsy.stats.trained_weapons or ())
    miss = resolve_attack(clumsy, target, rng=ScriptedRng([15, 15]))
    assert miss.outcome is Outcome.MISS
    deft = rogue()
    hit = resolve_attack(deft, target, rng=ScriptedRng([11, 1]))
    assert hit.outcome is Outcome.HIT


def test_a_creature_with_no_training_list_is_proficient_with_everything() -> None:
    stats = StatBlock(abilities=dict.fromkeys(Ability, 10), max_hp=10)
    assert stats.trained_weapons is None
    creature = Creature(name="m", stats=stats, position=Cell(1, 0), weapon=GREATSWORD)
    target = fighter()
    # 14 + 0 + 2 = 16 against 16, twice: the sword is Heavy and Strength is 10.
    hit = resolve_attack(creature, target, rng=ScriptedRng([14, 14, 1, 1]))
    assert hit.outcome is Outcome.HIT


def test_a_class_save_adds_the_proficiency_bonus() -> None:
    """Strength 18's +4 and the bonus +3; Wisdom 12's +1 alone."""
    character = fighter()
    assert save_bonus(character, Ability.STRENGTH) == 7
    assert save_bonus(character, Ability.CONSTITUTION) == 5
    assert save_bonus(character, Ability.WISDOM) == 1


def test_a_medicine_proficiency_adds_to_the_stabilising_check() -> None:
    """Wisdom 13's +1 and the bonus +2: a natural 7 makes 10. Without the
    proficiency it is 8."""
    victim = fighter()
    victim.hp = 0
    medic = rogue(skills=["acrobatics", "insight", "perception", "stealth"])
    assert "medicine" not in medic.stats.skills
    assert stabilize(medic, victim, rng=ScriptedRng([7])) is False
    # A Rogue cannot choose Medicine; a stat block can say it directly.
    trained = Creature(
        name="medic",
        stats=replace(medic.stats, skills=frozenset({"medicine"})),
        position=Cell(2, 0),
    )
    assert stabilize(trained, victim, rng=ScriptedRng([7])) is True


# -- arming -------------------------------------------------------------------


def test_arming_binds_the_gate_once_and_attaches_opportunity_attacks() -> None:
    build = load(spec())
    character = build.character(Cell(0, 0))
    world = World()
    world.seat(character, "party")
    bound = arm_character(character, build.apl, world, rng=ScriptedRng([]))
    assert bound.namespace is not None
    assert any(
        isinstance(source, OpportunityAttacks)
        for source in character.dispatcher.sources()
    )
    with pytest.raises(EngineAssemblyError):
        arm_character(character, build.apl, world, rng=ScriptedRng([]))
