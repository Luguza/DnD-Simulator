"""`Perturbation` against DESIGN.md § The perturbation vocabulary is closed and
CI-guarded, and the profiles the exemplar features declare."""

from dataclasses import FrozenInstanceError, fields
from types import SimpleNamespace
from typing import Any, Final, get_type_hints

import pytest

from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.rage import Rage
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.features.perturbation import (
    DEFENSIVE_KEYS,
    OFFENSIVE_KEYS,
    STRUCTURAL_FIELDS,
    Halved,
    Minus,
    Perturbation,
    Reduced,
    Resistance,
    Save,
)
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import Ability, DamageType, SaveRepeat
from interaction_fixtures import TABLES, creature

WISDOM: Final = Save(Ability.WISDOM)


def bless() -> Perturbation:
    return Perturbation(
        to_hit=Amount("1d4"),
        target_save=Amount("1d4"),
        targets="allies.within(30)",
        max_targets=3,
        duration=Duration.rounds(10),
        concentration=True,
    )


def hypnotic_pattern() -> Perturbation:
    return Perturbation(
        action_denied=True,
        speed=0,
        targets="enemies.in(template)",
        save=WISDOM,
        ends_on_damage=True,
        duration=Duration.minutes(1),
        concentration=True,
    )


def test_the_design_examples_list_only_their_perturbation_keys() -> None:
    assert bless().keys() == ("to_hit", "target_save")
    assert hypnotic_pattern().keys() == ("action_denied", "speed")


def test_the_design_examples_keep_their_structural_fields() -> None:
    buff, debuff = bless(), hypnotic_pattern()
    assert (buff.targets, buff.max_targets) == ("allies.within(30)", 3)
    assert buff.duration == debuff.duration == Duration.rounds(10)
    assert buff.concentration and debuff.concentration
    assert (buff.save, buff.ends_on_damage) == (None, False)
    assert (debuff.save, debuff.repeat) == (WISDOM, None)
    assert debuff.ends_on_damage


def test_unset_structure_means_the_owner_alone_with_no_way_out() -> None:
    profile = Perturbation(advantage=True)
    assert profile.targets == "self"
    assert profile.max_targets is None
    assert profile.duration is None
    assert not profile.concentration
    assert profile.save is None
    assert profile.repeat is None
    assert not profile.ends_on_damage


def test_the_key_tuples_partition_the_fields() -> None:
    names = [*OFFENSIVE_KEYS, *DEFENSIVE_KEYS, *STRUCTURAL_FIELDS]
    assert len(names) == len(set(names))
    assert set(names) == {field.name for field in fields(Perturbation)}


KEY_VALUES: Final[tuple[dict[str, Any], ...]] = (
    {"to_hit": 2},
    {"to_hit": Minus(Amount("1d4"))},
    {"advantage": True},
    {"damage_per_hit": Amount("1d6", 2)},
    {"extra_attacks": 1},
    {"crit_range": 19},
    {"target_ac": 2},
    {"target_save": Amount("1d4")},
    {"advantage_against": True},
    {"their_disadvantage": True},
    {"damage_taken": Resistance()},
    {"damage_taken": Halved()},
    {"damage_taken": Reduced(Amount("1d10", 3))},
    {"action_denied": True},
    {"speed": 0},
)


@pytest.mark.parametrize("values", KEY_VALUES, ids=str)
def test_one_perturbation_key_is_a_whole_profile(values: dict[str, Any]) -> None:
    assert Perturbation(**values).keys() == tuple(values)


def test_the_key_values_above_cover_every_perturbation_key() -> None:
    covered = {key for values in KEY_VALUES for key in values}
    assert covered == {*OFFENSIVE_KEYS, *DEFENSIVE_KEYS}


def test_keys_are_listed_offensive_first_whatever_the_order_given() -> None:
    profile = Perturbation(speed=0, target_ac=2, crit_range=19, to_hit=1)
    assert profile.keys() == ("to_hit", "crit_range", "target_ac", "speed")


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"advantage": False, "action_denied": False},
        {
            "targets": "enemies",
            "max_targets": 1,
            "duration": Duration.minutes(1),
            "concentration": True,
            "save": WISDOM,
            "repeat": SaveRepeat.TURN_END,
            "ends_on_damage": True,
        },
    ],
    ids=["nothing", "all-false", "structure-only"],
)
def test_a_profile_that_perturbs_nothing_is_refused(values: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="changes nothing"):
        Perturbation(**values)


def test_an_unknown_key_is_refused() -> None:
    unknown: dict[str, Any] = {"to_hit": 1, "push": 10}
    with pytest.raises(TypeError, match="push"):
        Perturbation(**unknown)


@pytest.mark.parametrize("repeat", SaveRepeat)
def test_a_repeat_needs_a_save_to_repeat(repeat: SaveRepeat) -> None:
    with pytest.raises(ValueError, match="repeat"):
        Perturbation(action_denied=True, repeat=repeat)
    held = Perturbation(action_denied=True, save=WISDOM, repeat=repeat)
    assert held.repeat is repeat


def test_repeat_is_typed_as_the_engines_enum() -> None:
    assert get_type_hints(Perturbation)["repeat"] == SaveRepeat | None


@pytest.mark.parametrize(
    "targets", ["self", "target", "trigger.attacker", "allies.within(10)", "enemies"]
)
def test_targets_start_at_a_root_of_the_policy_language(targets: str) -> None:
    assert Perturbation(advantage=True, targets=targets).targets == targets


@pytest.mark.parametrize("targets", ["", "party", "foes.within(10)", "ally", "Self"])
def test_an_unknown_targets_root_is_refused(targets: str) -> None:
    with pytest.raises(ValueError, match="targets"):
        Perturbation(advantage=True, targets=targets)


OUT_OF_RANGE: Final = (
    ("extra_attacks", 0),
    ("extra_attacks", -1),
    ("crit_range", 1),
    ("crit_range", 20),
    ("speed", -5),
    ("max_targets", 0),
)


@pytest.mark.parametrize(("name", "number"), OUT_OF_RANGE)
def test_a_number_no_rule_can_mean_is_refused(name: str, number: int) -> None:
    values: dict[str, Any] = {"to_hit": 1, name: number}
    with pytest.raises(ValueError, match=name):
        Perturbation(**values)


@pytest.mark.parametrize(("name", "number"), OUT_OF_RANGE)
def test_of_refuses_the_same_numbers_once_read(name: str, number: int) -> None:
    values: dict[str, Any] = {"to_hit": 1, name: lambda feature: feature.number}
    profile = Perturbation(**values)
    with pytest.raises(ValueError, match=name):
        profile.of(SimpleNamespace(number=number))


def test_of_reads_the_feature_and_leaves_the_rest() -> None:
    declared = Perturbation(
        to_hit=lambda feature: Amount("1d4", feature.bonus),
        target_ac=2,
        targets="allies",
        max_targets=lambda feature: feature.bonus,
        save=lambda feature: Save(Ability.WISDOM, feature.dc),
        repeat=SaveRepeat.TURN_START,
        concentration=True,
    )
    assert declared.of(SimpleNamespace(bonus=3, dc=15)) == Perturbation(
        to_hit=Amount("1d4", 3),
        target_ac=2,
        targets="allies",
        max_targets=3,
        save=Save(Ability.WISDOM, 15),
        repeat=SaveRepeat.TURN_START,
        concentration=True,
    )


def test_of_leaves_the_declaration_to_be_read_again() -> None:
    declared = Perturbation(damage_per_hit=lambda feature: feature.bonus)
    assert declared.of(SimpleNamespace(bonus=2)).damage_per_hit == 2
    assert declared.of(SimpleNamespace(bonus=4)).damage_per_hit == 4


def test_of_a_profile_that_reads_nothing_is_the_same_profile() -> None:
    assert hypnotic_pattern().of(object()) == hypnotic_pattern()


def test_a_profile_is_frozen() -> None:
    name = "to_hit"
    with pytest.raises(FrozenInstanceError):
        setattr(bless(), name, 5)


@pytest.mark.parametrize(("level", "bonus"), [(1, 2), (9, 3), (16, 4)])
def test_rage_adds_the_rage_damage_column(level: int, bonus: int) -> None:
    owner = creature("Barbarian", level=level, ac=None)
    declared = Rage.BUFF_PROFILE
    assert declared is not None
    profile = declared.of(Rage(owner, tables=TABLES))
    assert profile.keys() == ("damage_per_hit", "damage_taken")
    assert profile.damage_per_hit == bonus


def test_rage_resists_the_three_weapon_types_for_up_to_ten_minutes() -> None:
    profile = Rage.BUFF_PROFILE
    assert profile is not None
    assert profile.damage_taken == Resistance(
        frozenset({DamageType.BLUDGEONING, DamageType.PIERCING, DamageType.SLASHING})
    )
    assert profile.targets == "self"
    assert profile.duration == Duration.minutes(10)
    assert not profile.concentration
    assert Rage.DEBUFF_PROFILE is None


def test_uncanny_dodge_only_halves_what_its_owner_takes() -> None:
    profile = UncannyDodge.BUFF_PROFILE
    assert profile is not None
    assert profile.keys() == ("damage_taken",)
    assert profile.damage_taken == Halved()
    assert profile.targets == "self"
    assert UncannyDodge.DEBUFF_PROFILE is None


@pytest.mark.parametrize("feature", [Feature, SneakAttack])
def test_a_feature_that_is_no_buff_declares_no_profile(feature: type[Feature]) -> None:
    assert feature.BUFF_PROFILE is None
    assert feature.DEBUFF_PROFILE is None


@pytest.mark.parametrize(
    "key", ["to_hit", "damage_per_hit", "target_ac", "target_save"]
)
def test_a_quantity_of_zero_is_refused(key: str) -> None:
    zero: dict[str, Any] = {key: 0}
    with pytest.raises(ValueError, match="changes nothing"):
        Perturbation(**zero)
    read: dict[str, Any] = {key: lambda feature: 0}
    with pytest.raises(ValueError, match="changes nothing"):
        Perturbation(**read).of(None)


def test_a_defence_against_no_damage_type_is_refused() -> None:
    with pytest.raises(ValueError, match="no damage type"):
        Resistance(frozenset())
    with pytest.raises(ValueError, match="no damage type"):
        Reduced(Amount("1d10"), frozenset())
