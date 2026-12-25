"""The w3d contract for `Feature` and `Param`: a declaration that cannot work
fails while its class is being created, and a feature's table reads say which
kind of value they want (`docs/decisions.md` § w3d).

Registration is global, so every throwaway feature here has its own `test.` id
and is defined once.
"""

from types import MappingProxyType
from typing import Any, Final

import pytest

from dndsim.apl.expr import AplLoadError
from dndsim.content.tables import ClassTable
from dndsim.core.dice import Dice
from dndsim.core.errors import FeatureDeclarationError
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import StatBlock
from dndsim.features.base import FEATURE_REGISTRY, Feature, Tables
from dndsim.features.params import Param, check_with
from dndsim.rules.enums import Ability

_QUOTE: Final = ("XPHB 1", "You have a feature.")


class Tabled(Feature):
    __slots__ = ()

    ID = "test.features.tabled"
    CLASS = "Rogue"
    SOURCE_REF = _QUOTE


class Untabled(Feature):
    __slots__ = ()

    ID = "test.features.untabled"
    SOURCE_REF = _QUOTE


TABLES: Final[Tables] = MappingProxyType(
    {
        ("Rogue", None): ClassTable(
            "Rogue",
            MappingProxyType(
                {
                    # XPHB Rogue Features table.
                    "Sneak Attack": tuple(
                        Dice((lv + 1) // 2, 6) for lv in range(1, 21)
                    ),
                    "Proficiency Bonus": (2,) * 4
                    + (3,) * 4
                    + (4,) * 4
                    + (5,) * 4
                    + (6,) * 4,
                }
            ),
            None,
        )
    }
)


def creature(level: int = 5) -> Creature:
    return Creature(
        name="Owner",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)),
            max_hp=10,
            level=level,
        ),
        position=Cell(0, 0),
    )


def test_a_subclass_is_registered_by_its_id() -> None:
    assert FEATURE_REGISTRY["test.features.tabled"] is Tabled
    assert FEATURE_REGISTRY["test.features.untabled"] is Untabled


def test_a_feature_with_no_source_ref_is_refused() -> None:
    with pytest.raises(FeatureDeclarationError, match="SOURCE_REF"):

        class Unsourced(Feature):
            __slots__ = ()

            ID = "test.features.unsourced"

    assert "test.features.unsourced" not in FEATURE_REGISTRY


@pytest.mark.parametrize(
    "source_ref",
    [
        "XPHB 1",
        ("XPHB 1",),
        ("XPHB 1", "quote", "extra"),
        ("XPHB 1", ""),
        ("  ", "You have a feature."),
        ("XPHB 1", 7),
    ],
    ids=["string", "one", "three", "empty-quote", "blank-citation", "not-text"],
)
def test_a_malformed_source_ref_is_refused(source_ref: Any) -> None:
    # One id for every case: a refused class is never registered.
    with pytest.raises(FeatureDeclarationError, match="SOURCE_REF"):
        type(
            "Malformed",
            (Feature,),
            {
                "__slots__": (),
                "ID": "test.features.malformed",
                "SOURCE_REF": source_ref,
            },
        )
    assert "test.features.malformed" not in FEATURE_REGISTRY


def test_a_duplicate_id_is_refused() -> None:
    with pytest.raises(FeatureDeclarationError, match="already"):

        class Again(Feature):
            __slots__ = ()

            ID = "test.features.tabled"
            SOURCE_REF = _QUOTE

    assert FEATURE_REGISTRY["test.features.tabled"] is Tabled


def test_table_value_reads_the_owners_level() -> None:
    feature = Tabled(creature(level=5), tables=TABLES)
    assert feature.table_value("Sneak Attack") == Dice(3, 6)
    assert feature.table_dice("Sneak Attack") == Dice(3, 6)
    assert feature.table_int("Proficiency Bonus") == 3


def test_table_value_without_a_class_is_refused() -> None:
    with pytest.raises(FeatureDeclarationError, match="CLASS"):
        Untabled(creature(), tables=TABLES).table_value("Sneak Attack")


def test_a_number_asked_of_dice_and_dice_asked_of_a_number_are_refused() -> None:
    feature = Tabled(creature(), tables=TABLES)
    with pytest.raises(TypeError):
        feature.table_int("Sneak Attack")
    with pytest.raises(TypeError):
        feature.table_dice("Proficiency Bonus")


def test_a_table_or_column_that_is_not_there_is_a_key_error() -> None:
    with pytest.raises(KeyError):
        Tabled(creature()).table_value("Sneak Attack")
    with pytest.raises(KeyError):
        Tabled(creature(), tables=TABLES).table_value("Rages")


_PARAMS: Final = (Param("target", "who"), Param("slot_level", "which slot"))


def test_check_with_accepts_declared_names() -> None:
    check_with("test.features.tabled", _PARAMS, ["target", "slot_level"])
    check_with("test.features.tabled", _PARAMS, [])


def test_check_with_refuses_an_unknown_name_with_a_suggestion() -> None:
    with pytest.raises(AplLoadError, match="did you mean 'slot_level'"):
        check_with("test.features.tabled", _PARAMS, ["target", "slot_levle"])


def test_check_with_refuses_any_name_when_none_is_declared() -> None:
    with pytest.raises(AplLoadError, match="none"):
        check_with("test.features.tabled", (), ["target"])


@pytest.mark.parametrize("name", ["", "Target", "1st", "slot-level", "_x"])
def test_a_param_name_must_be_a_lowercase_identifier(name: str) -> None:
    with pytest.raises(ValueError):
        Param(name, "anything")
