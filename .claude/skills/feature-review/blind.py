"""Blind a golden test file for the reviewer pass.

`python blind.py tests/golden/test_x.py` prints the file with every comment and
docstring removed and every expected value in an `assert` replaced by
`EXPECTED_<n>` — an `assert` that is not an `==` or `is` becomes
`(<condition>) is EXPECTED_<n>`, an `assert`'s message and a case's `id` are dropped, and a
`parametrize` value, local literal or module constant that is the masked side
whole is masked too; `--key` prints what each `EXPECTED_<n>` stood for instead.
"""

import ast
import sys
from pathlib import Path


class _Mask(ast.NodeTransformer):
    def __init__(self) -> None:
        self.key: list[tuple[int, str]] = []
        self.params: set[str] = set()
        self.bare: set[str] = set()
        self.module_bare: set[str] = set()
        self.depth = 0

    def _expected_side(self, node: ast.expr) -> bool:
        """A hand-written value: a literal, or one naming a parametrized value."""
        return _literal(node) or any(
            isinstance(n, ast.Name) and n.id in self.params for n in ast.walk(node)
        )

    def _expected(self, node: ast.expr) -> ast.Name:
        self.key.append((node.lineno, ast.unparse(node)))
        if isinstance(node, ast.Name):
            self.bare.add(node.id)
        return ast.Name(id=f"EXPECTED_{len(self.key)}", ctx=ast.Load())

    def _truth(self, node: ast.expr, value: bool) -> ast.Compare:
        self.key.append((node.lineno, str(value)))
        name = ast.Name(id=f"EXPECTED_{len(self.key)}", ctx=ast.Load())
        return ast.Compare(left=node, ops=[ast.Is()], comparators=[name])

    def visit_Assert(self, node: ast.Assert) -> ast.Assert:
        node.msg = None
        test = node.test
        if isinstance(test, ast.Compare) and all(
            isinstance(op, ast.Eq | ast.Is) for op in test.ops
        ):
            if len(test.comparators) == 1 and self._expected_side(
                test.left
            ) > self._expected_side(test.comparators[0]):
                # Trap: `assert 23 == struck.damage` puts the expected value first.
                test.left = self._expected(test.left)
            else:
                test.comparators = [self._expected(c) for c in test.comparators]
        elif isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            node.test = self._truth(test.operand, False)
        else:
            node.test = self._truth(test, True)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        if self.depth:
            self.depth += 1
            self.generic_visit(node)
            self.depth -= 1
            return node
        self.depth = 1
        self.bare = set()
        self.params = {
            name
            for d in node.decorator_list
            if isinstance(d, ast.Call) and _is_parametrize(d)
            for name in _argnames(_parametrize_args(d)[0])
        }
        self.generic_visit(node)
        self.depth = 0
        self.module_bare |= self.bare
        # Trap: an expected value can be bound away from its assertion, by
        # `parametrize` or by a local `expected = 23`.
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call) and _is_parametrize(decorator):
                self._mask_cases(decorator)
        for statement in ast.walk(node):
            if (
                isinstance(statement, ast.Assign | ast.AnnAssign)
                and statement.value is not None
                and self._local(statement, self.bare)
            ):
                statement.value = self._expected(statement.value)
        return node

    def _local(self, statement: ast.Assign | ast.AnnAssign, bare: set[str]) -> bool:
        """True if the statement gives a literal to a name that is, whole, an
        expected value: `expected = 23`, not the `hp = 40` in `hp - 11`."""
        targets = (
            statement.targets
            if isinstance(statement, ast.Assign)
            else [statement.target]
        )
        return (
            statement.value is not None
            and _literal(statement.value)
            and any(isinstance(t, ast.Name) and t.id in bare for t in targets)
        )

    def _mask_cases(self, call: ast.Call) -> None:
        argnames, cases = _parametrize_args(call)
        call.keywords = [k for k in call.keywords if k.arg != "ids"]
        names = _argnames(argnames)
        if not isinstance(cases, ast.List | ast.Tuple):
            return
        for i, case in enumerate(cases.elts):
            values = _case_values(case)
            if values is None and len(names) == 1:
                if names[0] in self.bare:
                    cases.elts[i] = self._expected(case)
            elif values is not None:
                values[:] = [
                    self._expected(value) if name in self.bare else value
                    for name, value in zip(names, values, strict=False)
                ] + values[len(names) :]

    def visit_Module(self, node: ast.Module) -> ast.Module:
        self.generic_visit(node)
        # Trap: a module constant `DEALT = 23` is an expected value too.
        for statement in node.body:
            if (
                isinstance(statement, ast.Assign | ast.AnnAssign)
                and statement.value is not None
                and self._local(statement, self.module_bare)
            ):
                statement.value = self._expected(statement.value)
        return node

    def generic_visit(self, node: ast.AST) -> ast.AST:
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and _is_docstring(body[0]):
            node.body = body[1:] or [ast.Pass()]  # type: ignore[attr-defined]
        return super().generic_visit(node)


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
    if "--key" in argv:
        for n, (line, text) in enumerate(key, 1):
            print(f"EXPECTED_{n}  line {line}: {text}")
    else:
        print(blinded, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
