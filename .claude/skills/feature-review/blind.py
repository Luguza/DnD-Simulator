"""Blind a golden test file for the reviewer pass.

`python blind.py tests/golden/test_x.py` prints the file with every comment and
docstring removed and every expected value in an `assert` replaced by
`EXPECTED_<n>` — an `assert` that is not an `==` or `is` becomes
`(<condition>) is EXPECTED_<n>`, and a `parametrize` value the masked side
names is masked too; `--key` prints what each `EXPECTED_<n>` stood for instead.
"""

import ast
import sys
from pathlib import Path


class _Mask(ast.NodeTransformer):
    def __init__(self) -> None:
        self.key: list[tuple[int, str]] = []
        self.names: set[str] = set()

    def _expected(self, node: ast.expr) -> ast.Name:
        self.key.append((node.lineno, ast.unparse(node)))
        self.names.update(n.id for n in ast.walk(node) if isinstance(n, ast.Name))
        return ast.Name(id=f"EXPECTED_{len(self.key)}", ctx=ast.Load())

    def _truth(self, node: ast.expr, value: bool) -> ast.Compare:
        self.key.append((node.lineno, str(value)))
        name = ast.Name(id=f"EXPECTED_{len(self.key)}", ctx=ast.Load())
        return ast.Compare(left=node, ops=[ast.Is()], comparators=[name])

    def visit_Assert(self, node: ast.Assert) -> ast.Assert:
        test = node.test
        if isinstance(test, ast.Compare) and all(
            isinstance(op, ast.Eq | ast.Is) for op in test.ops
        ):
            test.comparators = [self._expected(c) for c in test.comparators]
        elif isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            node.test = self._truth(test.operand, False)
        else:
            node.test = self._truth(test, True)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        self.names = set()
        self.generic_visit(node)
        # Trap: an expected value bound by `parametrize` is in the decorator.
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call) and _is_parametrize(decorator):
                self._mask_cases(decorator)
        return node

    def _mask_cases(self, call: ast.Call) -> None:
        argnames, cases = call.args[0], call.args[1]
        names = _argnames(argnames)
        if not isinstance(cases, ast.List | ast.Tuple):
            return
        for i, case in enumerate(cases.elts):
            if len(names) == 1:
                if names[0] in self.names:
                    cases.elts[i] = self._expected(case)
            elif isinstance(case, ast.Tuple):
                case.elts = [
                    self._expected(value) if name in self.names else value
                    for name, value in zip(names, case.elts, strict=True)
                ]

    def generic_visit(self, node: ast.AST) -> ast.AST:
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and _is_docstring(body[0]):
            node.body = body[1:] or [ast.Pass()]  # type: ignore[attr-defined]
        return super().generic_visit(node)


def _is_parametrize(decorator: ast.Call) -> bool:
    return (
        isinstance(decorator.func, ast.Attribute)
        and decorator.func.attr == "parametrize"
        and len(decorator.args) >= 2
    )


def _argnames(node: ast.expr) -> list[str]:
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
