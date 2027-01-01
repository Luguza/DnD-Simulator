"""Every skill a feature compares with is one of the 18, as `SKILLS` writes it."""

import ast
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Final

import pytest

import dndsim.features
from dndsim.content.classes import SKILLS

FEATURES: Final = Path(dndsim.features.__file__).parent
SIDES: Final = ("skill", "skills")


def _strings(node: ast.AST, named: Mapping[str, ast.expr]) -> Iterator[str]:
    """The strings written in `node`, or in the module's constant it names."""
    for part in ast.walk(node):
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            yield part.value
        elif isinstance(part, ast.Name) and part.id in named:
            yield from _strings(named[part.id], {})


def compared_skills(source: str) -> set[str]:
    """The strings `source` compares with a `.skill` or `.skills`."""
    tree = ast.parse(source)
    named: dict[str, ast.expr] = {}
    for line in tree.body:
        if isinstance(line, ast.AnnAssign) and line.value is not None:
            if isinstance(line.target, ast.Name):
                named[line.target.id] = line.value
        elif isinstance(line, ast.Assign):
            named |= {t.id: line.value for t in line.targets if isinstance(t, ast.Name)}
    found: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        sides = [node.left, *node.comparators]
        if any(isinstance(s, ast.Attribute) and s.attr in SIDES for s in sides):
            found.update(text for side in sides for text in _strings(side, named))
    return found


def test_every_skill_a_feature_compares_with_exists() -> None:
    unknown = {
        str(path.relative_to(FEATURES)): sorted(wrong)
        for path in sorted(FEATURES.rglob("*.py"))
        if (wrong := compared_skills(path.read_text(encoding="utf-8")) - SKILLS)
    }
    assert unknown == {}


@pytest.mark.parametrize(
    ("source", "found"),
    [
        ('ctx.skill != "Stealth"', {"Stealth"}),
        ('"stealth" in me.stats.skills', {"stealth"}),
        ('_S: Final = frozenset({"a", "b"})\nctx.skill not in _S', {"a", "b"}),
        ('_S = ("a",)\nctx.skill in _S', {"a"}),
        ('ctx.ability == "a"', set()),
    ],
)
def test_the_comparison_is_found(source: str, found: set[str]) -> None:
    assert compared_skills(source) == found
