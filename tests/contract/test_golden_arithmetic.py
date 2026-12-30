"""Every golden that expects a number says where it comes from (`CODING_STANDARDS.md`
§ Evidence a feature PR must carry)."""

import ast
import io
import tokenize
from collections.abc import Iterator
from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def _numbers(side: ast.expr) -> Iterator[int]:
    """The integers written in one side of a comparison, but for 0 and 1, which
    are as often a count or "nothing" as a sum. A call's arguments are its input."""
    if isinstance(side, ast.Constant):
        if type(side.value) is int and side.value not in (0, 1):
            yield side.value
    elif isinstance(side, (ast.Tuple, ast.List, ast.Set)):
        for item in side.elts:
            yield from _numbers(item)
    elif isinstance(side, ast.Dict):
        for value in side.values:
            yield from _numbers(value)


def _unexplained(source: str) -> list[str]:
    """The tests of `source` that expect a number and hold no comment, their
    decorators included."""
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    comments = {token.start[0] for token in tokens if token.type == tokenize.COMMENT}
    found = []
    for test in ast.walk(ast.parse(source)):
        if not isinstance(test, ast.FunctionDef) or not test.name.startswith("test_"):
            continue
        first = min([test.lineno, *(each.lineno for each in test.decorator_list)])
        assert test.end_lineno is not None
        if comments.intersection(range(first, test.end_lineno + 1)):
            continue
        compared = [
            side
            for asserted in ast.walk(test)
            if isinstance(asserted, ast.Assert)
            for compare in ast.walk(asserted)
            if isinstance(compare, ast.Compare)
            for side in (compare.left, *compare.comparators)
        ]
        if any(True for side in compared for _ in _numbers(side)):
            found.append(test.name)
    return found


def test_a_golden_that_expects_a_number_has_its_working_beside_it() -> None:
    bare = {
        path.name: tests
        for path in sorted(GOLDEN.glob("test_*.py"))
        if (tests := _unexplained(path.read_text(encoding="utf-8")))
    }
    assert bare == {}


def test_what_counts_as_unexplained() -> None:
    source = """
def test_bare():
    assert strike([9, 5]).damage_dealt == 8

def test_in_a_dict():
    assert parts == {WEAPON: 8}

def test_worked():
    # 5 + 3 = 8.
    assert strike([9, 5]).damage_dealt == 8

@parametrize("dealt", [
    8,  # 5 + 3
])
def test_worked_in_a_case(dealt):
    assert strike([9, 5]).damage_dealt == 8

def test_nothing_expected():
    strike([9, 5])
    assert uses == 1 and dealt == 0 and hits(20)
"""
    assert _unexplained(source) == ["test_bare", "test_in_a_dict"]
