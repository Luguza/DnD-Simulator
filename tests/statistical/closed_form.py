"""What a line of attack is worth in closed form, with and without what a
`Perturbation` changes: the prediction a profile is measured against
(`ROADMAP.md` § The W0 debt register #104; `docs/decisions.md` § w3l).

It is exact: the damage of an attack is a distribution, so what is halved is
rounded face by face as the rules round it.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType
from typing import Any, Final, NamedTuple, TypeAlias

from dndsim.core.dice import Dice
from dndsim.features.perturbation import (
    DEFENSIVE_KEYS,
    OFFENSIVE_KEYS,
    Halved,
    Minus,
    Perturbation,
    Reduced,
    Resistance,
)
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import DamageType

__all__ = ["PREDICTED", "UNMEASURED", "Line", "Worth", "given", "p_fail", "worth"]

PREDICTED: Final = frozenset(
    {
        "to_hit",
        "advantage",
        "damage_per_hit",
        "extra_attacks",
        "crit_range",
        "target_ac",
        "target_save",
        "advantage_against",
        "their_disadvantage",
        "damage_taken",
        "action_denied",
    }
)
"""The perturbation keys `worth()` and `measure.py` predict a difference for."""

UNMEASURED: Final[Mapping[str, str]] = MappingProxyType(
    {
        "speed": "what lost Speed is worth is where everyone ends up, and nobody "
        "in the trial moves",
    }
)
"""The other keys, each with why a trial cannot measure it."""

assert PREDICTED | UNMEASURED.keys() == {*OFFENSIVE_KEYS, *DEFENSIVE_KEYS}

_Spread: TypeAlias = dict[int, float]
"""A whole number's distribution: each value and its probability."""


@dataclass(frozen=True, slots=True)
class Line:
    """One attack by `attacker` against `defender`; or, with a `save_bonus`,
    one saving throw `defender` makes against `armour_class` as its DC, a
    success halving the damage."""

    attacker: str
    defender: str
    to_hit: int
    armour_class: int
    dice: Dice | None
    flat: int
    damage_type: DamageType
    save_bonus: int | None = None
    riders: tuple[float, float, float] = (0.0, 0.0, 0.0)
    """What else it deals, on the average, on a miss, on any other hit and on a
    Critical Hit."""


class Worth(NamedTuple):
    """One attack: how often it hits, how often it is a Critical Hit, and its
    mean damage on a miss, on any other hit and on a Critical Hit. For a save,
    `hit` is how often it fails."""

    hit: float
    critical: float
    missed: float
    plain: float
    doubled: float

    @property
    def damage(self) -> float:
        """The mean over everything it can come to."""
        return (1 - self.hit) * self.missed + self.hit * self.per_hit

    @property
    def per_hit(self) -> float:
        """The mean of one that hits."""
        if not self.hit:
            return 0.0
        doubled = self.critical / self.hit
        return (1 - doubled) * self.plain + doubled * self.doubled


@cache
def _thrown(dice: Dice | None, times: int = 1) -> tuple[tuple[int, float], ...]:
    """What `times` as many of `dice` come to."""
    spread: _Spread = {0: 1.0}
    if dice is None:
        return tuple(spread.items())
    for _ in range(dice.count * times):
        thrown: defaultdict[int, float] = defaultdict(float)
        for total, chance in spread.items():
            for face in range(1, dice.sides + 1):
                thrown[total + face] += chance / dice.sides
        spread = dict(thrown)
    return tuple(spread.items())


def _plus(spread: _Spread, quantity: Any, *, double: bool = False) -> _Spread:
    """`spread` with a `Quantity` added, its dice doubled on a Critical Hit."""
    sign = 1
    if isinstance(quantity, Minus):
        sign, quantity = -1, quantity.amount
    if not isinstance(quantity, Amount):
        return {value + quantity: chance for value, chance in spread.items()}
    thrown = _thrown(quantity.dice, 2 if double else 1)
    found: defaultdict[int, float] = defaultdict(float)
    for value, chance in spread.items():
        for face, likely in thrown:
            found[value + sign * (face + quantity.flat)] += chance * likely
    return dict(found)


def _set(profiles: Iterable[Perturbation], key: str) -> list[Any]:
    """What each of `profiles` that sets `key` sets it to."""
    values = [getattr(profile, key) for profile in profiles]
    return [value for value in values if value is not None and value is not False]


def _mean(spread: _Spread) -> float:
    return sum(value * chance for value, chance in spread.items())


def p_fail(bonus: int, dc: int, changed: Sequence[Any] = ()) -> float:
    """How often d20 + `bonus`, with every quantity of `changed`, misses `dc`;
    a natural 20 or 1 decides nothing."""
    spread: _Spread = {bonus: 1.0}
    for quantity in changed:
        spread = _plus(spread, quantity)
    return sum(
        chance * min(max(dc - value - 1, 0), 20) / 20
        for value, chance in spread.items()
    )


def worth(
    line: Line,
    attacker: Sequence[Perturbation] = (),
    defender: Sequence[Perturbation] = (),
    *,
    foes: bool = False,
) -> Worth:
    """`line` with the profiles on each side of it applied. `foes` is whether
    the attacker is an enemy, whose rolls `their_disadvantage` then spoils from
    either side. A `Read` in a profile must have been read."""

    def landed(*, critical: bool) -> float:
        spread = _rolled(line, 2 if critical else 1)
        for extra in _set(attacker, "damage_per_hit"):
            spread = _plus(spread, extra, double=critical)
        return _mean(_defended(spread, defender, line.damage_type))

    if line.save_bonus is not None:
        full = _rolled(line)
        half = _defended(full, defender, line.damage_type, halvings=1)
        fails = p_fail(
            line.save_bonus, line.armour_class, _set(defender, "target_save")
        )
        whole = _mean(_defended(full, defender, line.damage_type))
        return Worth(fails, 0.0, _mean(half), whole, 0.0)

    needed: _Spread = {line.armour_class - line.to_hit: 1.0}
    for quantity in _set(defender, "target_ac"):
        needed = _plus(needed, quantity)
    for quantity in _set(attacker, "to_hit"):
        needed = _plus(needed, _less(quantity))
    edge = _edge(attacker, defender, foes=foes)
    range_ = min([20, *_set(attacker, "crit_range")])
    hit = critical = 0.0
    for natural in range(1, 21):
        chance = _natural(natural, edge)
        lands = 1.0 if natural == 20 else 0.0
        if 1 < natural < 20:
            lands = sum(c for least, c in needed.items() if natural >= least)
        hit += chance * lands
        if natural >= range_:
            critical += chance * lands
    missed, plain, doubled = line.riders
    return Worth(
        hit,
        critical,
        missed,
        landed(critical=False) + plain,
        landed(critical=True) + doubled,
    )


def given(
    line: Line,
    roll: tuple[int, int],
    before: tuple[Sequence[Perturbation], Sequence[Perturbation]],
    added: tuple[Sequence[Perturbation], Sequence[Perturbation]] = ((), ()),
    *,
    foes: bool = False,
) -> float:
    """What `line` deals on the average, knowing its `roll`, the d20 and the
    total, with the profiles `before` on the attacker and on the defender; and
    what it then deals with those `added` too. For a save, the d20 is not read."""
    natural, total = roll
    attacker = (*before[0], *added[0])
    defender = (*before[1], *added[1])
    found = worth(line, attacker, defender, foes=foes)
    gained: _Spread = {0: 1.0}
    if line.save_bonus is not None:
        for quantity in _set(added[1], "target_save"):
            gained = _plus(gained, quantity)
        fails = sum(c for n, c in gained.items() if total + n < line.armour_class)
        return fails * found.plain + (1 - fails) * found.missed
    for quantity in _set(before[1], "target_ac") + _set(added[1], "target_ac"):
        gained = _plus(gained, _less(quantity))
    for quantity in _set(added[0], "to_hit"):
        gained = _plus(gained, quantity)
    edge = _edge(attacker, defender, foes=foes)
    was = _edge(before[0], before[1], foes=foes)
    if edge == was:
        faces = [natural]
    elif was == 0:
        better = max if edge > 0 else min
        faces = [better(natural, other) for other in range(1, 21)]
    else:
        # Which of its two dice is the one left cannot be known.
        return found.damage
    range_ = min([20, *_set(attacker, "crit_range")])
    mean = 0.0
    for face in faces:
        base = total - natural + face
        lands = sum(c for n, c in gained.items() if base + n >= line.armour_class)
        if face in (1, 20):
            lands = float(face == 20)
        dealt = found.doubled if face >= range_ else found.plain
        mean += lands * dealt + (1 - lands) * found.missed
    return mean / len(faces)


def _edge(
    attacker: Sequence[Perturbation], defender: Sequence[Perturbation], *, foes: bool
) -> int:
    """1 with Advantage, -1 with Disadvantage, 0 with neither or both."""
    helped = any(_set(attacker, "advantage") + _set(defender, "advantage_against"))
    spoiled = foes and any(
        _set(attacker, "their_disadvantage") + _set(defender, "their_disadvantage")
    )
    return helped - spoiled


def _rolled(line: Line, times: int = 1) -> _Spread:
    return {v + line.flat: chance for v, chance in _thrown(line.dice, times)}


def _less(quantity: Any) -> Any:
    """`quantity` with its sign turned."""
    if isinstance(quantity, Minus):
        return quantity.amount
    return Minus(quantity) if isinstance(quantity, Amount) else -quantity


def _natural(face: int, edge: int) -> float:
    """How often a d20 shows `face`, with Advantage at an `edge` of 1 and
    Disadvantage at -1."""
    if edge == 0:
        return 1 / 20
    better = face if edge > 0 else 21 - face
    return (2 * better - 1) / 400


def _defended(
    spread: _Spread,
    defender: Sequence[Perturbation],
    damage_type: DamageType,
    *,
    halvings: int = 0,
) -> _Spread:
    """`spread` after the defences: reductions, halvings, then Resistance,
    each rounded down, as XPHB "Damage and Healing" orders them."""
    taken = _set(defender, "damage_taken")
    for less in taken:
        if isinstance(less, Reduced) and damage_type in less.types:
            spread = _plus(spread, Minus(less.amount))
    halvings += sum(isinstance(less, Halved) for less in taken)
    halvings += any(
        isinstance(less, Resistance) and damage_type in less.types for less in taken
    )
    found: defaultdict[int, float] = defaultdict(float)
    for value, chance in spread.items():
        found[max(value, 0) >> halvings] += chance
    return dict(found)
