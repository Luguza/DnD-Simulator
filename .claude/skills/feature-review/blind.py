"""Blind a golden test file for the reviewer pass.

`python blind.py tests/golden/test_x.py` prints the file with every comment,
docstring, `assert` message, case `id` and test name dropped, and every
expected value replaced by `EXPECTED_<n>`:

- the expected side of an `==` or `is` in an `assert`; a literal operand of any
  other comparison, or the answer set of an `in`, in place; through `and`,
  `or`, `not`, a conditional expression, a call's arguments and a
  comprehension's element and filters; an `assert` with none becomes
  `(<condition>) is EXPECTED_<n>`;
- whatever is bound to a name every read of which lies inside a masked value:
  a `parametrize` case, a local or module binding (`=`, `+=`, a `for`), a
  class constant read as `self.X`, a fixture's `params` (only the columns a
  test unpacks as expected values), a fixture's or helper's `return` or
  `yield`, and an argument passed to a helper's (or `self.` method's)
  parameter so read, or its default, through any chain of helpers.

A comparison in an `assert` still showing a number as an operand after that,
a `parametrize` on a class, or one whose cases are not written out in the
decorator, is a shape this script does not cover: `main` refuses the file
and names the line rather than print a leak (`docs/decisions.md` § w3k, the
coverage limit).
`--key` prints what each `EXPECTED_<n>` stood for instead.
"""

import ast
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path


class _Mask(ast.NodeTransformer):
    def __init__(self) -> None:
        self.key: list[tuple[int, str]] = []
        self.params: set[str] = set()
        self.inside: Counter[str] = Counter()
        self.module_inside: Counter[str] = Counter()
        self.fixtures: set[str] = set()
        self.bound: set[str] = set()
        self.module_bound: set[str] = set()
        self.depth = 0
        self.tests = 0
        self.helpers: dict[str, dict[str, int]] = {}
        self.attrs: set[str] = set()
        self.parts: dict[str, set[int]] = {}

    def _hand_written(self, node: ast.expr) -> bool:
        """A literal, or a parametrized value or a name bound only to
        literals, named whole."""
        return (
            _literal(node)
            or (
                isinstance(node, ast.Name)
                and node.id in self.params | self.bound | self.module_bound
            )
            or _class_constant(node, self.attrs)
        )

    def _expected(self, node: ast.expr) -> ast.Name:
        self.key.append((node.lineno, ast.unparse(node)))
        self.inside.update(_loads(node, self.attrs))
        return ast.Name(id=f"EXPECTED_{len(self.key)}", ctx=ast.Load())

    def _truth(self, node: ast.expr, value: bool) -> ast.Compare:
        self.key.append((node.lineno, str(value)))
        name = ast.Name(id=f"EXPECTED_{len(self.key)}", ctx=ast.Load())
        return ast.Compare(left=node, ops=[ast.Is()], comparators=[name])

    def _written(self, node: ast.expr, answers: bool = False) -> bool:
        """Hand-written; as the answer set of an `in`, also any display or a
        `range(...)` of hand-written bounds."""
        if self._hand_written(node):
            return True
        if not answers:
            return False
        if isinstance(node, ast.Tuple | ast.List | ast.Set):
            return True
        return (
            isinstance(node, ast.Call)
            and _called(node) in {"range", "set", "frozenset"}
            and all(self._hand_written(a) for a in node.args)
        )

    def visit_Assert(self, node: ast.Assert) -> ast.Assert:
        node.msg = None
        masked = len(self.key)
        self.generic_visit(node)
        node.test = self._condition(node.test)
        if len(self.key) == masked:
            test = node.test
            if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
                node.test = self._truth(test.operand, False)
            else:
                node.test = self._truth(test, True)
        return node

    def _condition(self, test: ast.expr) -> ast.expr:
        """Masks the expected values in each comparison of a condition,
        through `and`, `or`, `not`, a conditional expression, a call's
        arguments and a comprehension; a call that relates a measured value
        to hand-written ones (`isclose(s.mean, 5.5)`) has those masked."""
        if isinstance(test, ast.Call):
            arguments = [*test.args, *(k.value for k in test.keywords)]
            if not all(self._hand_written(a) for a in arguments):
                test.args = [
                    self._expected(a) if self._hand_written(a) else a
                    for a in test.args
                ]
                for keyword in test.keywords:
                    if self._hand_written(keyword.value):
                        keyword.value = self._expected(keyword.value)
            test.args = [self._condition(a) for a in test.args]
            for keyword in test.keywords:
                keyword.value = self._condition(keyword.value)
        elif isinstance(test, ast.GeneratorExp | ast.ListComp | ast.SetComp):
            test.elt = self._condition(test.elt)
            for generator in test.generators:
                generator.ifs = [self._condition(i) for i in generator.ifs]
        elif isinstance(test, ast.BoolOp):
            test.values = [self._condition(v) for v in test.values]
        elif isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            test.operand = self._condition(test.operand)
        elif isinstance(test, ast.IfExp):
            test.body = self._condition(test.body)
            test.orelse = self._condition(test.orelse)
        elif isinstance(test, ast.Compare):
            self._compare(test)
        return test

    def _compare(self, test: ast.Compare) -> None:
        # Trap: `len([r for r in log if r.damage == 23]) == 1` hides a second
        # comparison inside the measured side.
        for operand in (test.left, *test.comparators):
            for inner in ast.walk(operand):
                if isinstance(inner, ast.GeneratorExp | ast.ListComp | ast.SetComp):
                    self._condition(inner)
        if all(isinstance(op, ast.Eq | ast.Is) for op in test.ops):
            if len(test.comparators) == 1 and self._hand_written(test.left) > (
                self._hand_written(test.comparators[0])
            ):
                # Trap: `assert 23 == struck.damage` puts the expected value first.
                test.left = self._expected(test.left)
            else:
                test.comparators = [self._expected(c) for c in test.comparators]
            return
        # Trap: `assert x in (11, 12)` carries its answer in the condition.
        if self._written(test.left):
            test.left = self._expected(test.left)
        test.comparators = [
            self._expected(c)
            if self._written(c, isinstance(op, ast.In | ast.NotIn))
            else c
            for op, c in zip(test.ops, test.comparators, strict=True)
        ]

    def visit_Call(self, node: ast.Call) -> ast.Call:
        self.generic_visit(node)
        hidden = self.helpers.get(_called(node), {})
        if hidden and (
            isinstance(node.func, ast.Name)
            or isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in {"self", "cls"}
        ):
            # Trap: `check(s, 23)` hands the expected value to a helper's assert.
            node.args = [
                self._expected(a)
                if i in hidden.values() and not isinstance(a, ast.Starred)
                else a
                for i, a in enumerate(node.args)
            ]
            for keyword in node.keywords:
                if keyword.arg in hidden:
                    keyword.value = self._expected(keyword.value)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        if self.depth:
            self.depth += 1
            self.generic_visit(node)
            self.depth -= 1
            return node
        self.depth = 1
        if node.name.startswith("test"):
            self.tests += 1
            node.name = f"test_{self.tests}"
        self.inside = Counter()
        loads = _loads(node, self.attrs)
        self.bound = _literal_names(ast.walk(node))
        self.params = {
            name
            for d in node.decorator_list
            if isinstance(d, ast.Call) and _is_parametrize(d)
            for name in _argnames(_parametrize_args(d)[0])
        }
        self.generic_visit(node)
        self.depth = 0
        # Trap: an expected value can be bound away from its assertion, by
        # `parametrize`, a fixture or a local `expected = 23`, through other
        # names; a name also read as an input stays visible.
        hidden = self._settle(list(ast.walk(node)), loads)
        self.fixtures |= {
            a.arg for a in node.args.args if a.arg in hidden - self.params
        }
        if not node.name.startswith("test"):
            self._mask_helper(node, hidden - self.params)
        self.module_inside += self.inside
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call) and _is_parametrize(decorator):
                self._mask_cases(decorator, hidden)
        return node

    def _mask_helper(self, helper: ast.FunctionDef, hidden: set[str]) -> None:
        """Records which of a helper's arguments its asserts read only as
        expected values, and masks their defaults."""
        positional = helper.args.args
        if positional and positional[0].arg in {"self", "cls"}:
            positional = positional[1:]
        self.helpers[helper.name] = {
            a.arg: i for i, a in enumerate(positional) if a.arg in hidden
        } | {a.arg: -1 for a in helper.args.kwonlyargs if a.arg in hidden}
        defaults = helper.args.defaults
        with_default = positional[len(positional) - len(defaults) :]
        helper.args.defaults = [
            self._expected(d) if a.arg in hidden else d
            for a, d in zip(with_default, defaults, strict=True)
        ]
        helper.args.kw_defaults = [
            self._expected(d) if d is not None and a.arg in hidden else d
            for a, d in zip(helper.args.kwonlyargs, helper.args.kw_defaults, strict=True)
        ]

    def _settle(self, nodes: list[ast.AST], loads: Counter[str]) -> set[str]:
        """Masks bindings until none is left whose every read is masked;
        returns the names so hidden."""
        while True:
            hidden = {n for n, c in self.inside.items() if c >= loads[n]}
            if not self._mask_bindings(nodes, hidden):
                return hidden

    def _mask_bindings(self, nodes: list[ast.AST], bare: set[str]) -> bool:
        """Masks what is bound to a name in `bare` — `expected = 15 + bonus`,
        `hp, dealt = 30, 10`, `expected += 3`, `for want in (23, 11)`. True if
        it masked anything."""
        masked = len(self.key)
        for node in nodes:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    node.value = self._bind(target, node.value, bare)
            elif isinstance(node, ast.AnnAssign | ast.AugAssign) and node.value:
                node.value = self._bind(node.target, node.value, bare)
            elif isinstance(node, ast.For | ast.AsyncFor | ast.comprehension):
                if isinstance(node.iter, ast.List | ast.Tuple | ast.Set):
                    node.iter.elts = [
                        self._bind(node.target, e, bare) for e in node.iter.elts
                    ]
                else:
                    node.iter = self._bind(node.target, node.iter, bare)
        return len(self.key) > masked

    def _bind(self, target: ast.expr, value: ast.expr, bare: set[str]) -> ast.expr:
        if isinstance(value, ast.Name) and value.id.startswith("EXPECTED_"):
            return value
        if (
            isinstance(target, ast.Tuple | ast.List)
            and isinstance(value, ast.Tuple | ast.List)
            and len(target.elts) == len(value.elts)
        ):
            value.elts = [
                self._bind(t, v, bare)
                for t, v in zip(target.elts, value.elts, strict=True)
            ]
            return value
        if isinstance(target, ast.Tuple | ast.List):
            hidden = [
                i
                for i, t in enumerate(target.elts)
                if isinstance(t, ast.Name) and t.id in bare
            ]
            if len(hidden) == len(target.elts):
                return self._expected(value)
            # Trap: `level, rages = case` unpacks an input beside the expected
            # value; only the fixture's `rages` column is masked.
            if hidden and isinstance(value, ast.Name):
                self.parts.setdefault(value.id, set()).update(hidden)
            return value
        if any(isinstance(n, ast.Name) and n.id in bare for n in ast.walk(target)):
            return self._expected(value)
        return value

    def _mask_cases(self, call: ast.Call, hidden: set[str]) -> None:
        argnames, cases = _parametrize_args(call)
        call.keywords = [k for k in call.keywords if k.arg != "ids"]
        names = _argnames(argnames)
        if not isinstance(cases, ast.List | ast.Tuple):
            return
        for i, case in enumerate(cases.elts):
            values = _case_values(case)
            if values is None and len(names) == 1:
                if names[0] in hidden:
                    cases.elts[i] = self._expected(case)
            elif values is not None:
                values[:] = [
                    self._expected(value) if name in hidden else value
                    for name, value in zip(names, values, strict=False)
                ] + values[len(names) :]

    def visit_Module(self, node: ast.Module) -> ast.Module:
        # Trap: a class constant `DEALT = 23` is read as `self.DEALT`.
        constants = [
            statement
            for c in node.body
            if isinstance(c, ast.ClassDef)
            for statement in c.body
            if not isinstance(statement, ast.FunctionDef | ast.ClassDef)
        ]
        self.attrs = _literal_names(n for c in constants for n in ast.walk(c))
        loads = _loads(node, self.attrs)
        self.module_bound = _literal_names(
            n
            for statement in node.body
            if not isinstance(statement, ast.FunctionDef | ast.ClassDef)
            for n in ast.walk(statement)
        )
        if node.body and _is_docstring(node.body[0]):
            node.body = node.body[1:]
        # A helper is visited before the tests that call it, so its call sites
        # know which arguments are expected values.
        for statement in _helpers_first(node.body):
            self.visit(statement)
        self.bound = set()
        for helper in node.body:
            if isinstance(helper, ast.FunctionDef) and (
                helper.name in self.fixtures
                or 0 < loads[helper.name] <= self.module_inside[helper.name]
            ):
                self._mask_returns(helper)
            elif isinstance(helper, ast.FunctionDef) and helper.name in self.parts:
                self._mask_params(helper, self.parts[helper.name])
        # Trap: a module constant `DEALT = 23` is an expected value too, but
        # only if no test reads it as an input.
        self.inside = self.module_inside
        self._settle([*node.body, *constants], loads)
        return node

    def _mask_returns(self, fixture: ast.FunctionDef) -> None:
        self.inside = Counter()
        loads = _loads(fixture, self.attrs)
        for node in ast.walk(fixture):
            if isinstance(node, ast.Return | ast.Yield) and node.value is not None:
                node.value = self._expected(node.value)
        self._mask_params(fixture, None)
        self._settle(list(ast.walk(fixture)), loads)
        self.module_inside += self.inside

    def _mask_params(self, fixture: ast.FunctionDef, parts: set[int] | None) -> None:
        """Masks a fixture's `params`: whole, or in each case only the
        elements at `parts`, the positions a test unpacks as expected values."""
        for decorator in fixture.decorator_list:
            if not (isinstance(decorator, ast.Call) and _called(decorator) == "fixture"):
                continue
            decorator.keywords = [k for k in decorator.keywords if k.arg != "ids"]
            for keyword in decorator.keywords:
                if keyword.arg != "params":
                    continue
                cases = keyword.value
                if parts is None or not isinstance(cases, ast.List | ast.Tuple):
                    keyword.value = self._expected(cases)
                    continue
                for case in cases.elts:
                    if isinstance(case, ast.Tuple | ast.List):
                        case.elts = [
                            self._expected(e) if i in parts else e
                            for i, e in enumerate(case.elts)
                        ]

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.ClassDef:
        if not self.depth and node.name.startswith("Test"):
            self.tests += 1
            node.name = f"Test{self.tests}"
        if node.body and _is_docstring(node.body[0]):
            node.body = node.body[1:] or [ast.Pass()]
        for statement in _helpers_first(node.body):
            self.visit(statement)
        return node

    def generic_visit(self, node: ast.AST) -> ast.AST:
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and _is_docstring(body[0]):
            node.body = body[1:] or [ast.Pass()]  # type: ignore[attr-defined]
        return super().generic_visit(node)


def _helpers_first(body: list[ast.stmt]) -> list[ast.stmt]:
    """The helpers, each after the helpers it calls, then the rest in order."""
    helpers = {s.name: s for s in body if _is_helper(s)}
    ordered: list[ast.stmt] = []

    def place(name: str) -> None:
        helper = helpers.pop(name, None)
        if helper is None:
            return
        for call in ast.walk(helper):
            if isinstance(call, ast.Call):
                place(_called(call))
        ordered.append(helper)

    for name in list(helpers):
        place(name)
    return ordered + [s for s in body if not _is_helper(s)]


def _is_helper(statement: ast.stmt) -> bool:
    return isinstance(statement, ast.FunctionDef) and not (
        statement.name.startswith("test")
    )


def _loads(node: ast.AST, attrs: set[str]) -> Counter[str]:
    """Names read, counting `self.X` or `cls.X` as `X` for a class constant."""
    return Counter(
        n.id if isinstance(n, ast.Name) else n.attr
        for n in ast.walk(node)
        if isinstance(n, ast.Name)
        and isinstance(n.ctx, ast.Load)
        or _class_constant(n, attrs)
    )


def _class_constant(node: ast.AST, attrs: set[str]) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.ctx, ast.Load)
        and node.attr in attrs
        and isinstance(node.value, ast.Name)
        and node.value.id in {"self", "cls"}
    )


def _literal_names(nodes: Iterable[ast.AST]) -> set[str]:
    """The names that every binding among `nodes` gives a literal value."""
    nodes = list(nodes)
    literal = {
        id(target)
        for node in nodes
        if isinstance(node, ast.Assign | ast.AnnAssign)
        and node.value is not None
        and _literal(node.value)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name)
    }
    stores = [
        n for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
    ]
    return {n.id for n in stores if id(n) in literal} - {
        n.id for n in stores if id(n) not in literal
    }


def _is_parametrize(decorator: ast.Call) -> bool:
    return isinstance(decorator.func, ast.Attribute) and (
        decorator.func.attr == "parametrize"
    )


def _parametrize_args(call: ast.Call) -> tuple[ast.expr | None, ast.expr | None]:
    """`argnames` and `argvalues`, passed by position or by keyword."""
    given: list[ast.expr | None] = [*call.args[:2], None, None][:2]
    for keyword in call.keywords:
        if keyword.arg == "argnames":
            given[0] = keyword.value
        elif keyword.arg == "argvalues":
            given[1] = keyword.value
    return given[0], given[1]


def _case_values(case: ast.expr) -> list[ast.expr] | None:
    """A case's values, as a list to edit in place: a tuple's elements or a
    `pytest.param`'s positional arguments; None for a bare single value."""
    if isinstance(case, ast.Tuple):
        return case.elts
    if isinstance(case, ast.Call) and _called(case) == "param":
        case.keywords = [k for k in case.keywords if k.arg != "id"]
        return case.args
    return None


def _called(call: ast.Call) -> str:
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    return func.id if isinstance(func, ast.Name) else ""


def _literal(node: ast.expr) -> bool:
    """True if the expression is written out in full: it reads no name."""
    return not any(
        isinstance(n, ast.Name | ast.Attribute | ast.Call | ast.Subscript)
        for n in ast.walk(node)
    )


def _argnames(node: ast.expr | None) -> list[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [name.strip() for name in node.value.split(",")]
    if isinstance(node, ast.List | ast.Tuple):
        return [str(e.value) for e in node.elts if isinstance(e, ast.Constant)]
    return []


def _is_docstring(statement: ast.stmt) -> bool:
    return (
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Constant)
        and isinstance(statement.value.value, str)
    )


def leaks(blinded: str) -> list[int]:
    """The lines of a blinded file this script cannot vouch for: a comparison
    inside an `assert` that still has an operand written out as a number, a
    `parametrize` on a class, and a `parametrize` whose cases are not written
    out in the decorator."""
    lines: set[int] = set()
    for node in ast.walk(ast.parse(blinded)):
        if isinstance(node, ast.Assert):
            lines.update(
                compare.lineno
                for compare in ast.walk(node)
                if isinstance(compare, ast.Compare)
                and any(
                    _shows_a_number(o) for o in (compare.left, *compare.comparators)
                )
            )
        elif isinstance(node, ast.ClassDef | ast.FunctionDef):
            for decorator in node.decorator_list:
                if not (isinstance(decorator, ast.Call) and _is_parametrize(decorator)):
                    continue
                cases = _parametrize_args(decorator)[1]
                if isinstance(node, ast.ClassDef) or not isinstance(
                    cases, ast.List | ast.Tuple
                ):
                    lines.add(decorator.lineno)
    return sorted(lines)


def _shows_a_number(operand: ast.expr) -> bool:
    return _literal(operand) and any(
        isinstance(n, ast.Constant)
        and isinstance(n.value, int | float | complex)
        and not isinstance(n.value, bool)
        for n in ast.walk(operand)
    )


def blind(source: str) -> tuple[str, list[tuple[int, str]]]:
    """Returns the blinded source and, in order, each masked value's line and
    source text."""
    mask = _Mask()
    tree = mask.visit(ast.parse(source))
    return ast.unparse(ast.fix_missing_locations(tree)) + "\n", mask.key


def main(argv: list[str]) -> int:
    paths = [a for a in argv if a != "--key"]
    if len(paths) != 1:
        print("usage: blind.py [--key] tests/golden/test_x.py", file=sys.stderr)
        return 2
    blinded, key = blind(Path(paths[0]).read_text())
    shown = leaks(blinded)
    if shown:
        lines = ", ".join(map(str, shown))
        print(
            f"blind.py: blinded line(s) {lines} may still show an expected value;"
            " rewrite them in a covered shape or mask them by hand",
            file=sys.stderr,
        )
        return 1
    if "--key" in argv:
        for n, (line, text) in enumerate(key, 1):
            print(f"EXPECTED_{n}  line {line}: {text}")
    else:
        print(blinded, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
