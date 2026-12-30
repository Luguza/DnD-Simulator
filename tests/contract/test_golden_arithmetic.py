"""A golden that expects a number says where it comes from (`CODING_STANDARDS.md`
§ Evidence a feature PR must carry).

Only the plain ways to write one are read, those `test_what_counts_as_unexplained`
lists. Any other, and whether the comment is the working, is the reviewer's to see.
"""

import ast
import io
import tokenize
from collections import defaultdict
from collections.abc import Iterator, Mapping
from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def _pairs(target: ast.expr, value: ast.expr) -> Iterator[tuple[str, ast.expr]]:
    """Each name `target` binds, with what `value` gives it as far as it is
    written out."""
    if isinstance(target, ast.Name):
        yield target.id, value
    elif isinstance(target, ast.Tuple) and isinstance(value, (ast.Tuple, ast.List)):
        for name, item in zip(target.elts, value.elts, strict=False):
            yield from _pairs(name, item)


def _cases(decorator: ast.expr) -> Iterator[tuple[str, ast.expr]]:
    """Each argument a `parametrize` gives, with its value in each case."""
    if not isinstance(decorator, ast.Call) or len(decorator.args) < 2:
        return
    names, cases = decorator.args[:2]
    if isinstance(names, ast.Constant):
        written = [name.strip() for name in str(names.value).split(",")]
    elif isinstance(names, (ast.Tuple, ast.List)):
        written = [str(ast.literal_eval(name)) for name in names.elts]
    else:
        return
    for case in cases.elts if isinstance(cases, (ast.Tuple, ast.List)) else ():
        if isinstance(case, ast.Call):  # pytest.param(...)
            values = case.args
        elif len(written) > 1 and isinstance(case, (ast.Tuple, ast.List)):
            values = case.elts
        else:
            values = [case]
        yield from zip(written, values, strict=False)


def _bound(module: ast.Module, test: ast.FunctionDef) -> dict[str, list[ast.expr]]:
    """What each name in `test` may stand for: a case's value, an assignment in
    the test or the module, or the items a `for` goes through."""
    found: dict[str, list[ast.expr]] = defaultdict(list)
    for decorator in test.decorator_list:
        for name, value in _cases(decorator):
            found[name].append(value)
    for node in (*module.body, *ast.walk(test)):
        pairs: list[tuple[ast.expr, ast.expr]] = []
        if isinstance(node, ast.Assign):
            pairs = [(target, node.value) for target in node.targets]
        elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
            pairs = [(node.target, node.value)] if node.value is not None else []
        elif isinstance(node, ast.For) and isinstance(node.iter, (ast.Tuple, ast.List)):
            pairs = [(node.target, item) for item in node.iter.elts]
        for target, value in pairs:
            for name, item in _pairs(target, value):
                found[name].append(item)
    return found


def _is_class(called: ast.expr) -> bool:
    """Whether `called` is spelled as a class is."""
    name = called.attr if isinstance(called, ast.Attribute) else ast.unparse(called)
    return name[:1].isupper()


def _numbers(side: ast.expr, bound: Mapping[str, list[ast.expr]]) -> Iterator[int]:
    """The integers in one side of a comparison, written there or bound to a name
    there, but for 0 and 1, which are as often a count or "nothing" as a sum. What
    a class is called with is part of the value expected; what a function is
    called with is its input. A sum written out is its own working."""
    if isinstance(side, ast.Constant):
        if type(side.value) is int and side.value not in (0, 1):
            yield side.value
    elif isinstance(side, (ast.Tuple, ast.List, ast.Set)):
        for item in side.elts:
            yield from _numbers(item, bound)
    elif isinstance(side, ast.Dict):
        for value in side.values:
            yield from _numbers(value, bound)
    elif isinstance(side, ast.UnaryOp):
        yield from _numbers(side.operand, bound)
    elif isinstance(side, ast.Call) and _is_class(side.func):
        for value in (*side.args, *(keyword.value for keyword in side.keywords)):
            yield from _numbers(value, bound)
    elif isinstance(side, ast.Name):
        for value in bound.get(side.id, ()):
            yield from _numbers(value, {})


def _unexplained(source: str) -> list[str]:
    """The tests of `source` that expect a number and hold no comment, their
    decorators included."""
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    comments = {token.start[0] for token in tokens if token.type == tokenize.COMMENT}
    found = []
    module = ast.parse(source)
    for test in ast.walk(module):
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
        bound = _bound(module, test)
        if any(True for side in compared for _ in _numbers(side, bound)):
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

@parametrize(("d20", "dealt"), [(15, 14), (14, 29)])
def test_bare_in_a_case(d20, dealt):
    assert burnt(d20) == dealt

@parametrize("d20, lands", [(13, True), (14, False)])
def test_only_the_input_is_a_number(d20, lands):
    assert falls(d20) is lands

def test_bare_in_a_loop():
    for side, ends in (("enemy", 3), ("ally", 2)):
        assert last_round(side) == ends

def test_bare_in_a_name():
    left = 52
    assert foe.hp == left

def test_bare_in_an_annotated_name():
    left: dict[str, int] = {WEAPON: 8}
    assert parts == left

def test_bare_in_a_class():
    assert outcome == FightOutcome(rounds=1, damage=32)

def test_nothing_expected():
    strike([9, 5])
    assert uses == 1 and dealt == 0 and hits(20)
"""
    assert _unexplained(source) == [
        "test_bare",
        "test_in_a_dict",
        "test_bare_in_a_case",
        "test_bare_in_a_loop",
        "test_bare_in_a_name",
        "test_bare_in_an_annotated_name",
        "test_bare_in_a_class",
    ]
