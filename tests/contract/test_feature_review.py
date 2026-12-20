"""The reviewer pass's blinding script (`docs/decisions.md` § w3k)."""

import ast
import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
GOLDENS = sorted((ROOT / "tests" / "golden").glob("test_*.py"))


def _load() -> ModuleType:
    path = ROOT / ".claude" / "skills" / "feature-review" / "blind.py"
    spec = importlib.util.spec_from_file_location("feature_review_blind", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


blind = _load().blind

SOURCE = '''"""Module docstring with the author's arithmetic: 8 + 15 = 23."""


def test_x(strike) -> None:
    """3d6 is 15."""
    # 4 + 5 + 6 = 15
    struck = strike([12, 5, 4, 5, 6])  # trailing note
    assert struck.damage == 23
    assert struck.outcome is Outcome.HIT
    assert GATE in policy.asked
    assert not target.can_react()
    assert a == b == 4
'''


def test_comments_docstrings_and_expected_values_are_hidden() -> None:
    blinded, key = blind(SOURCE)
    for leak in ("#", '"""', "23", "15", "Outcome.HIT", "== 4"):
        assert leak not in blinded
    assert "strike([12, 5, 4, 5, 6])" in blinded
    assert "assert (GATE in policy.asked) is EXPECTED_3" in blinded
    assert "assert target.can_react() is EXPECTED_4" in blinded
    assert "assert a == EXPECTED_5 == EXPECTED_6" in blinded
    assert [text for _, text in key] == ["23", "Outcome.HIT", "True", "False"] + [
        "b",
        "4",
    ]
    assert [line for line, _ in key] == [8, 9, 10, 11, 12, 12]


PARAMETRIZED = """
@pytest.mark.parametrize(("level", "rages"), [(1, 2), (20, 6)])
def test_y(level, rages) -> None:
    assert uses(level) == rages


@pytest.mark.parametrize("taken", [4, 9])
def test_z(taken) -> None:
    assert hit(taken).hp == 40 - taken
"""


def test_a_parametrized_expected_value_is_hidden_in_the_decorator() -> None:
    blinded, key = blind(PARAMETRIZED)
    assert "[(1, EXPECTED_2), (20, EXPECTED_3)]" in blinded
    assert "[4, 9]" in blinded
    assert [text for _, text in key] == ["rages", "2", "6", "40 - taken"]


LEAKS = """
@pytest.mark.parametrize(
    ("level", "rages"), [(1, 2), pytest.param(20, 6, id="capstone six")]
)
def test_a(level, rages) -> None:
    assert uses(level) == rages, "the Rages column: 2 at 1, 6 at 20"


@pytest.mark.parametrize(argnames="rages", argvalues=[3], ids=["three"])
def test_b(rages) -> None:
    assert rages == uses(3)
    assert struck == (Outcome.MISS, 0, {})
"""


def test_messages_ids_keyword_cases_and_a_left_hand_expected_value_are_hidden() -> None:
    blinded, key = blind(LEAKS)
    for leak in ("column", "capstone", "three", ", 6", "[3]"):
        assert leak not in blinded
    assert "pytest.param(20, EXPECTED_3)" in blinded
    assert "assert EXPECTED_4 == uses(3)" in blinded
    assert "assert struck == EXPECTED_5" in blinded
    assert "argvalues=[EXPECTED_6]" in blinded
    assert [text for _, text in key] == [
        "rages",
        "2",
        "6",
        "rages",
        "(Outcome.MISS, 0, {})",
        "3",
    ]


DISTANT = """
@pytest.mark.parametrize("taken", [4, 9])
def test_c(taken) -> None:
    class Local(HookSource):
        @hook("on_hit")
        def noted(self, ctx) -> R:
            return R.SKIPPED

    assert hit(taken).hp == 40 - taken


def test_d() -> None:
    expected = 23
    assert struck.damage == expected
    assert 23 == struck.damage
    total: int = 17
    assert struck.damage == total
    hp = 40
    target = dummy(max_hp=hp)
    assert target.hp == hp - 11
"""


def test_a_nested_def_a_local_literal_and_a_literal_on_the_left_are_hidden() -> None:
    blinded, key = blind(DISTANT)
    assert "[4, 9]" in blinded
    assert "expected = EXPECTED_6" in blinded
    assert "total: int = EXPECTED_7" in blinded
    assert "assert EXPECTED_3 == struck.damage" in blinded
    assert "23" not in blinded
    assert "17" not in blinded
    assert "hp = 40" in blinded
    assert [text for _, text in key] == [
        "40 - taken",
        "expected",
        "23",
        "total",
        "hp - 11",
        "23",
        "17",
    ]


INPUTS = """
DEALT = 23
ROLLS = [12, 5]


@pytest.mark.parametrize(("roll", "dealt"), [(4, 7), (6, 9)])
def test_e(roll, dealt) -> None:
    assert struck(roll).damage == roll + 3
    assert struck(roll).total == dealt


def test_f() -> None:
    assert strike(ROLLS).damage == DEALT
"""


def test_an_input_stays_visible_and_a_module_constant_is_hidden() -> None:
    blinded, key = blind(INPUTS)
    assert "[(4, EXPECTED_3), (6, EXPECTED_4)]" in blinded
    assert "DEALT = EXPECTED_6" in blinded
    assert "ROLLS = [12, 5]" in blinded
    assert "23" not in blinded
    assert [text for _, text in key] == ["roll + 3", "dealt", "7", "9", "DEALT", "23"]


SECOND_REVIEW = """
@pytest.mark.parametrize(("level", "rages"), [(1, 2), (20, 6)])
def test_the_rages_column_sets_the_uses(level, rages) -> None:
    assert rages == uses(level)


@pytest.mark.parametrize("roll", [4])
def test_g(roll) -> None:
    assert 7 == struck(roll).damage
    expected = 15 + rage_bonus(3)
    assert struck(roll).damage == expected
    exp_hp, exp_dmg = 30, 10
    assert target.hp == exp_hp
    assert struck(roll).damage in (11, 12)
    assert GATE not in policy.asked


class TestRageResistsFire:
    def test_fire_is_not_halved(self) -> None:
        assert taken == 9
"""


def test_a_tie_an_arithmetic_binding_a_set_and_a_test_name_are_hidden() -> None:
    blinded, key = blind(SECOND_REVIEW)
    for leak in ("rages_column", "Fire", "fire", "(1, 2)", "15 +", "30", "(11, 12)"):
        assert leak not in blinded
    assert "assert EXPECTED_1 == uses(level)" in blinded
    assert "[(1, EXPECTED_2), (20, EXPECTED_3)]" in blinded
    assert "assert EXPECTED_4 == struck(roll).damage" in blinded
    assert "exp_hp, exp_dmg = (EXPECTED_10, 10)" in blinded
    assert "assert struck(roll).damage in EXPECTED_7" in blinded
    assert "assert (GATE not in policy.asked) is EXPECTED_8" in blinded
    assert "def test_1(level, rages)" in blinded
    assert "class Test3:" in blinded
    assert [text for _, text in key] == [
        "rages",
        "2",
        "6",
        "7",
        "expected",
        "exp_hp",
        "(11, 12)",
        "True",
        "15 + rage_bonus(3)",
        "30",
        "9",
    ]


THIRD_REVIEW = """
HP = 40


@pytest.mark.parametrize("roll, want", [(5, 23)])
def test_h(roll, want) -> None:
    got = want
    assert hit(roll).damage == got
    base = 20
    total = base
    assert hit(roll).damage == total
    expected = 20
    expected += 3
    assert hit(roll).damage == expected
    for dealt in (23, 11):
        assert hit(roll).damage == dealt


def test_i() -> None:
    target = dummy(max_hp=HP)
    assert target.hp == HP - 8


def test_j() -> None:
    assert target.hp == HP
"""


def test_a_chain_an_augmented_binding_a_loop_and_a_shared_input_are_handled() -> None:
    blinded, key = blind(THIRD_REVIEW)
    for leak in ("23", "base = 20", "+= 3", "(23, 11)"):
        assert leak not in blinded
    assert "[(5, EXPECTED_12)]" in blinded
    assert "for dealt in (EXPECTED_9, EXPECTED_10)" in blinded
    assert "HP = 40" in blinded
    assert "assert target.hp == HP - 8" not in blinded
    assert sorted(text for _, text in key) == sorted(
        ["got", "total", "expected", "dealt", "HP - 8", "HP"]
        + ["want", "base", "20", "20", "3", "23", "11", "23"]
    )


FOURTH_REVIEW = """
@pytest.fixture
def expected() -> int:
    return 23


def test_k(strike, expected) -> None:
    assert strike([1]).damage == expected


def test_l() -> None:
    hp = 40
    d = dummy(hp)
    assert d.hp == hp
    dealt = 23
    assert d.hp == 40 - dealt
"""


def test_an_input_read_whole_a_fixture_and_an_expression_operand_are_handled() -> None:
    blinded, key = blind(FOURTH_REVIEW)
    assert "23" not in blinded
    assert "return EXPECTED_" in blinded
    assert "hp = 40" in blinded
    assert "dummy(hp)" in blinded
    assert "dealt = EXPECTED_" in blinded
    assert sorted(text for _, text in key) == sorted(
        ["expected", "hp", "40 - dealt", "23", "23"]
    )


FIFTH_REVIEW = """
def _want() -> int:
    return 23


def test_m() -> None:
    expected = 11
    assert expected == target.hp
    assert target.hp == _want()
"""


def test_a_bound_name_on_the_left_and_a_helper_return_are_hidden() -> None:
    blinded, key = blind(FIFTH_REVIEW)
    for leak in ("23", "11"):
        assert leak not in blinded
    assert "assert EXPECTED_1 == target.hp" in blinded
    assert sorted(text for _, text in key) == sorted(
        ["expected", "_want()", "11", "23"]
    )


SIXTH_REVIEW = """
def check(s, want):
    assert s.damage == want


def test_n() -> None:
    check(strike([1]), 23)
    expect(s, want=19)
    assert s.hp == 31 and s.temp == 5
    assert not s.hp == 29
    assert s.outcome in (Outcome.HIT, Outcome.CRITICAL)
    assert s.hp in range(20, 25)
    assert Condition.PRONE in target.conditions
"""


def test_a_helper_argument_a_boolean_condition_and_an_answer_set_are_hidden() -> None:
    blinded, key = blind(SIXTH_REVIEW.replace("expect(", "check("))
    shown = re.sub(r"EXPECTED_\d+", "", blinded)
    for leak in ("23", "19", "31", "5", "29", "Outcome", "range"):
        assert leak not in shown
    assert "(Condition.PRONE in target.conditions) is EXPECTED_" in blinded
    assert sorted(text for _, text in key) == sorted(
        [
            "want",
            "23",
            "19",
            "31",
            "5",
            "29",
            "(Outcome.HIT, Outcome.CRITICAL)",
            "range(20, 25)",
            "True",
        ]
    )


SEVENTH_REVIEW = """
class TestX:
    def test_o(self) -> None:
        self.check(strike([10, 3, 4]), 11)
        self.check_default(strike([1]))
        assert all(h.damage == 13 for h in hits)
        assert s.ok and math.isclose(s.mean, 5.5)

    def check(self, s, want):
        assert s.damage == want

    def check_default(self, s, want=17):
        assert s.damage == want
"""


def test_a_method_helper_a_default_a_generator_and_a_predicate_call_are_hidden() -> (
    None
):
    blinded, key = blind(SEVENTH_REVIEW)
    shown = re.sub(r"EXPECTED_\d+", "", blinded)
    for leak in ("11", "13", "17", "5.5"):
        assert leak not in shown
    assert "strike([10, 3, 4])" in blinded
    assert sorted(text for _, text in key) == sorted(
        ["want", "want", "17", "11", "13", "5.5"]
    )


EIGHTH_REVIEW = """
@pytest.fixture
def want():
    yield 17


def outer(s, v):
    inner(s, v)


def inner(s, w):
    assert s.hp == w


@pytest.fixture(params=[(1, 2), (5, 3)], ids=["a", "b"])
def case(request):
    return request.param


class TestX:
    DEALT = 23

    def test_p(self, strike) -> None:
        assert strike.damage == self.DEALT


def test_q(strike, want) -> None:
    assert strike.damage == want


def test_r(s) -> None:
    outer(s, 31)


def test_s(case) -> None:
    level, rages = case
    assert uses(level) == rages
"""


def test_a_yield_a_nested_helper_a_class_constant_and_fixture_params_are_hidden() -> (
    None
):
    blinded, key = blind(EIGHTH_REVIEW)
    shown = re.sub(r"EXPECTED_\d+", "", blinded)
    for leak in ("17", "31", "23", "2)", "3)", "ids"):
        assert leak not in shown
    assert "(1, EXPECTED_" in blinded
    assert "(5, EXPECTED_" in blinded
    assert "level, rages = case" in blinded
    assert sorted(text for _, text in key) == sorted(
        ["w", "v", "self.DEALT", "want", "31", "rages", "17", "2", "3", "23"]
    )


@pytest.mark.parametrize("golden", GOLDENS, ids=lambda p: p.name)
def test_every_golden_blinds_to_a_module_with_one_mask_per_comparison(
    golden: Path,
) -> None:
    blinded, key = blind(golden.read_text())
    tree = ast.parse(blinded)
    masks = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and node.id.startswith("EXPECTED_")
    }
    assert masks == {f"EXPECTED_{n}" for n in range(1, len(key) + 1)}
    assert "#" not in blinded


def test_a_comprehension_filter_is_masked_inside_a_call() -> None:
    blinded, key = blind(
        "def test_t(log):\n"
        "    assert len([r for r in log if r.damage == 23]) == 1\n"
        "    assert [r for r in log if r.damage == 23]\n"
    )
    assert "23" not in re.sub(r"EXPECTED_\d+", "", blinded)
    assert [text for _, text in key] == ["23", "1", "23"]


def test_a_shape_the_script_does_not_cover_is_refused_not_leaked() -> None:
    module = _load()
    blinded, _ = module.blind(
        "def test_t(log):\n    assert any(map(lambda r: r.damage == 23, log))\n"
    )
    assert module.leaks(blinded) == [2]


@pytest.mark.parametrize("golden", GOLDENS, ids=lambda p: p.name)
def test_every_golden_blinds_without_a_leak(golden: Path) -> None:
    module = _load()
    blinded, _ = module.blind(golden.read_text())
    assert module.leaks(blinded) == []


@pytest.mark.parametrize(
    "source",
    [
        "CASES = [(1, 2), (20, 6)]\n\n\n"
        "@pytest.mark.parametrize(('level', 'rages'), CASES)\n"
        "def test_t(level, rages):\n    assert uses(level) == rages\n",
        "@pytest.mark.parametrize(('level', 'rages'), [(1, 2), (20, 6)])\n"
        "class TestRages:\n"
        "    def test_t(self, level, rages):\n        assert uses(level) == rages\n",
    ],
    ids=["cases-from-a-name", "on-a-class"],
)
def test_a_parametrize_the_script_cannot_mask_is_refused(source: str) -> None:
    module = _load()
    blinded, _ = module.blind(source)
    assert module.leaks(blinded)
