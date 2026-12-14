"""Blind a golden test file for the reviewer pass.

`python blind.py tests/golden/test_x.py` prints the file with every comment and
docstring removed and every expected value in an `assert` replaced by
`EXPECTED_<n>` — an `assert` that is not an `==` or `is` becomes
`(<condition>) is EXPECTED_<n>`; `--key` prints what each `EXPECTED_<n>` stood for instead.
"""

import ast
import sys
from pathlib import Path


class _Mask(ast.NodeTransformer):
    def __init__(self) -> None:
        self.key: list[tuple[int, str]] = []

    def _expected(self, node: ast.expr) -> ast.Name:
        self.key.append((node.lineno, ast.unparse(node)))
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

    def generic_visit(self, node: ast.AST) -> ast.AST:
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and _is_docstring(body[0]):
            node.body = body[1:] or [ast.Pass()]  # type: ignore[attr-defined]
        return super().generic_visit(node)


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
