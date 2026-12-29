"""`unreachable()`, which entries of an APL can never fire: a condition no
state satisfies, or an earlier entry that always takes the action first.

What is reported is certain; what is not reported may still be dead
(`docs/decisions.md` § w3b).
"""

import ast
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Final, NamedTuple, TypeAlias

from dndsim.apl.apl import Apl, CompiledEntry
from dndsim.apl.expr import Compiled
from dndsim.apl.schema import GROUP_ROOTS
from dndsim.creatures.resources import MAX_SLOT_LEVEL

__all__ = ["Unreachable", "unreachable"]


class Unreachable(NamedTuple):
    """An entry that can never fire, by its place in the list from 1, and why."""

    entry: int
    reason: str


class _Range(NamedTuple):
    """Every number from `lo` to `hi`, both included; only the integers among
    them when `whole`. A truth value is 0 or 1, a group its length."""

    lo: float
    hi: float
    whole: bool = False


_Facts: TypeAlias = Mapping[str, _Range]
"""What is known of the value of each expression, by its canonical text."""

_ANYTHING: Final = _Range(-math.inf, math.inf)
_COUNT: Final = _Range(0, math.inf, True)
_TRUTH: Final = _Range(0, 1, True)
_CREATURE: Final[Mapping[str, _Range]] = {
    "hp": _COUNT,
    "max_hp": _COUNT,
    "hp_pct": _Range(0, 1),
    "ac": _COUNT,
    "reach_ft": _COUNT,
    "speed_ft": _COUNT,
    "down": _TRUTH,
}
_PATHS: Final[Mapping[str, _Range]] = {
    "trigger.crit": _TRUTH,
    "trigger.damage_estimate": _COUNT,
    "self.slots.highest": _Range(0, MAX_SLOT_LEVEL, True),
}

_LIMIT: Final = 64
"""The most alternatives followed at once; past it, none of them is used."""

_BIG: Final = 1e15
"""A number past this is only known to be past it: floats, which the bounds
are moved by, no longer tell whole numbers apart."""

_NEGATED: Final[Mapping[type[ast.cmpop], type[ast.cmpop]]] = {
    ast.Lt: ast.GtE,
    ast.LtE: ast.Gt,
    ast.Gt: ast.LtE,
    ast.GtE: ast.Lt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
}
_MIRRORED: Final[Mapping[type[ast.cmpop], type[ast.cmpop]]] = {
    ast.Gt: ast.Lt,
    ast.GtE: ast.LtE,
}


def unreachable(apl: Apl) -> tuple[Unreachable, ...]:
    """The entries of `apl` that can never fire, in list order."""
    found: list[Unreachable] = []
    entries = apl.compiled
    conditions = [_parse(entry.if_) for entry in entries]
    for index, entry in enumerate(entries):
        condition = conditions[index]
        if not _assume(condition, True, {}):
            found.append(Unreachable(index + 1, "its if: can never hold"))
            continue
        for earlier in range(index):
            if _takes_first(entries[earlier], entry) and not _all(
                ((condition, True), (conditions[earlier], False)), {}
            ):
                reason = f"entry {earlier + 1} takes the same action first"
                found.append(Unreachable(index + 1, reason))
                break
    return tuple(found)


def _takes_first(earlier: CompiledEntry, later: CompiledEntry) -> bool:
    """Whether `earlier`, its `if:` passing, leaves `later` nothing to do."""
    if (earlier.action, earlier.gate, earlier.weapon, earlier.option) != (
        later.action,
        later.gate,
        later.weapon,
        later.option,
    ):
        return False
    if later.move is not None and later.move.selector is not None:
        # It walks when its condition holds, whatever became of the action.
        return False
    if _same_pick(earlier.target, later.target):
        return True
    # Aimed at different creatures, one `if:` about `target` is two questions.
    return earlier.target is None and not earlier.reads_target


def _same_pick(one: Compiled | None, other: Compiled | None) -> bool:
    if one is None or other is None:
        return one is other
    return one.source == other.source and not any(
        path.startswith("target.") for path in one.reads
    )


class _Canonical(ast.NodeTransformer):
    """`enemies.alive` written as the bare `enemies` it is the same as."""

    def visit_Attribute(self, node: ast.Attribute) -> ast.expr:
        if node.attr == "alive" and _is_group_root(node.value):
            return node.value
        self.generic_visit(node)
        return node


def _parse(condition: Compiled | None) -> ast.expr:
    if condition is None:
        return ast.Constant(True)
    tree = ast.parse(condition.source.strip(), mode="eval")
    written: ast.expr = _Canonical().visit(tree.body)
    return written


def _is_group_root(node: ast.expr) -> bool:
    return isinstance(node, ast.Name) and node.id in GROUP_ROOTS


# --- what an expression can be --------------------------------------------------


def _meet(one: _Range, other: _Range) -> _Range | None:
    """What is in both, or `None` when nothing is."""
    lo, hi = max(one.lo, other.lo), min(one.hi, other.hi)
    whole = one.whole or other.whole
    if whole:
        lo = lo if math.isinf(lo) else math.ceil(lo)
        hi = hi if math.isinf(hi) else math.floor(hi)
    return _Range(lo, hi, whole) if lo <= hi else None


def _value(node: ast.expr, facts: _Facts) -> _Range:
    """Every value `node` can have when `facts` hold."""
    possible = _unaided(node, facts)
    known = facts.get(ast.dump(node))
    if known is None:
        return possible
    # `_narrow()` is what finds that the two contradict each other.
    return _meet(possible, known) or known


def _unaided(node: ast.expr, facts: _Facts) -> _Range:
    if isinstance(node, ast.Constant):
        number = node.value
        if not isinstance(number, int | float) or abs(number) > _BIG:
            return _ANYTHING
        return _Range(number, number, isinstance(number, int))
    if isinstance(node, ast.Name):
        return _COUNT if node.id in GROUP_ROOTS else _ANYTHING
    if isinstance(node, ast.Attribute):
        if _is_group_root(node.value):
            return _COUNT
        return _CREATURE.get(node.attr) or _PATHS.get(ast.unparse(node), _ANYTHING)
    if isinstance(node, ast.Call):
        method = node.func
        if isinstance(method, ast.Attribute) and _is_group_root(method.value):
            return _COUNT
        return _ANYTHING
    if isinstance(node, ast.Compare | ast.BoolOp):
        return _TRUTH
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.Not):
            return _TRUTH
        inner = _value(node.operand, facts)
        return _Range(-inner.hi, -inner.lo, inner.whole)
    if isinstance(node, ast.BinOp):
        return _arithmetic(node, _value(node.left, facts), _value(node.right, facts))
    if isinstance(node, ast.IfExp):
        body, orelse = _value(node.body, facts), _value(node.orelse, facts)
        return _Range(
            min(body.lo, orelse.lo),
            max(body.hi, orelse.hi),
            body.whole and orelse.whole,
        )
    return _ANYTHING


def _bounded(lo: float, hi: float, whole: bool) -> _Range:
    if lo < -_BIG:
        lo = -math.inf
    if hi > _BIG:
        hi = math.inf
    return _Range(min(lo, _BIG), max(hi, -_BIG), whole)


def _arithmetic(node: ast.BinOp, left: _Range, right: _Range) -> _Range:
    whole = left.whole and right.whole
    if isinstance(node.op, ast.Add):
        return _bounded(left.lo + right.lo, left.hi + right.hi, whole)
    if isinstance(node.op, ast.Sub):
        return _bounded(left.lo - right.hi, left.hi - right.lo, whole)
    if isinstance(node.op, ast.Mult):
        return _corners(left, right, _product, whole)
    # The grammar divides by a written-out number that is not zero.
    if isinstance(node.op, ast.Div) and right.lo == right.hi:
        return _corners(left, right, lambda a, b: a / b, False)
    return _ANYTHING


def _product(one: float, other: float) -> float:
    # Zero times an unbounded number is zero, not the float's `nan`.
    return one * other if one and other else 0


def _corners(
    left: _Range, right: _Range, combine: Callable[[float, float], float], whole: bool
) -> _Range:
    ends = [combine(a, b) for a in left[:2] for b in right[:2]]
    return _bounded(min(ends), max(ends), whole)


# --- what follows from an expression being true, or false ------------------------


def _all(claims: Sequence[tuple[ast.expr, bool]], facts: _Facts) -> list[_Facts]:
    """`_assume()` of every one of `claims` at once."""
    ways = [facts]
    # Twice: what a later claim says narrows what an earlier one can mean.
    for _ in range(2):
        for node, truth in claims:
            ways = [new for way in ways for new in _assume(node, truth, way)]
            if len(ways) > _LIMIT:
                return [facts]
    return ways


def _any(claims: Iterable[tuple[ast.expr, bool]], facts: _Facts) -> list[_Facts]:
    ways = [new for node, truth in claims for new in _assume(node, truth, facts)]
    return [facts] if len(ways) > _LIMIT else ways


def _assume(node: ast.expr, truth: bool, facts: _Facts) -> list[_Facts]:
    """What is known once `node` turns out `truth`, one entry for each way it
    can; empty when it cannot."""
    if isinstance(node, ast.BoolOp):
        claims = [(value, truth) for value in node.values]
        together = isinstance(node.op, ast.And) is truth
        return _all(claims, facts) if together else _any(claims, facts)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return _assume(node.operand, not truth, facts)
    if isinstance(node, ast.IfExp):
        return [
            *_all(((node.test, True), (node.body, truth)), facts),
            *_all(((node.test, False), (node.orelse, truth)), facts),
        ]
    if isinstance(node, ast.Compare):
        if len(node.ops) > 1:
            operands = [node.left, *node.comparators]
            steps = zip(operands, node.ops, operands[1:], strict=False)
            pairs: list[ast.expr] = [
                ast.Compare(left, [op], [right]) for left, op, right in steps
            ]
            return _assume(ast.BoolOp(ast.And(), pairs), truth, facts)
        settled = _narrow(node, _Range(truth, truth), facts)
        if settled is None:
            return []
        op = type(node.ops[0])
        related = _relate(
            node.left, op if truth else _NEGATED[op], node.comparators[0], settled
        )
        return [] if related is None else [related]
    bounds = _Range(1, math.inf) if truth else _Range(-math.inf, 0)
    narrowed = _narrow(node, bounds, facts)
    return [] if narrowed is None else [narrowed]


def _narrow(node: ast.expr, bounds: _Range, facts: _Facts) -> _Facts | None:
    """`facts` with `node` inside `bounds`, or `None` when it cannot be."""
    key = ast.dump(node)
    possible = _meet(_unaided(node, facts), bounds)
    if possible is not None and key in facts:
        possible = _meet(possible, facts[key])
    return None if possible is None else {**facts, key: possible}


def _relate(
    left: ast.expr, op: type[ast.cmpop], right: ast.expr, facts: _Facts
) -> _Facts | None:
    """`facts` with `left op right`, or `None` when it cannot be."""
    if op in _MIRRORED:
        return _relate(right, _MIRRORED[op], left, facts)
    a, b = _value(left, facts), _value(right, facts)
    if op is ast.NotEq:
        a, b = _without(a, b), _without(b, a)
        if a.lo > a.hi or b.lo > b.hi:
            return None
    elif op is ast.Eq:
        a, b = b, a
    elif op is ast.LtE:
        a, b = _Range(-math.inf, b.hi), _Range(a.lo, math.inf)
    else:
        a, b = _Range(-math.inf, _below(b.hi)), _Range(_above(a.lo), math.inf)
    narrowed = _narrow(left, _Range(a.lo, a.hi), facts)
    return None if narrowed is None else _narrow(right, _Range(b.lo, b.hi), narrowed)


def _without(one: _Range, other: _Range) -> _Range:
    """`one` less the single value `other` has, where that is an end of it."""
    if other.lo != other.hi:
        return one
    lo = _above(one.lo) if one.lo == other.lo else one.lo
    hi = _below(one.hi) if one.hi == other.lo else one.hi
    return _Range(lo, hi, one.whole)


def _below(value: float) -> float:
    return value if math.isinf(value) else math.nextafter(value, -math.inf)


def _above(value: float) -> float:
    return value if math.isinf(value) else math.nextafter(value, math.inf)
