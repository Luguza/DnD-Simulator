"""The golden harness: what `strike` returns, the bag that attributes rolled
damage to its source, and the two fixtures (`docs/decisions.md` § w3a).

A golden asserts exact integers, so its unit of work is fixed by its script:
every generator `scripted_rng` hands out must be consumed to the last face by
the end of the test, and `strike` resolves exactly one attack. A directory's
`conftest.py` imports the fixtures to use them (`docs/decisions.md` § w3h).
"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any, NamedTuple

import pytest

from dndsim.core.dice import Dice
from dndsim.core.rng import Rng, ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.attack import FreshContexts, resolve_attack
from dndsim.hooks.contexts import DamageBag, DamagePart
from dndsim.rules.enums import DamageType, Outcome

__all__ = [
    "ScriptedRngFactory",
    "Strike",
    "Struck",
    "TallyContexts",
    "scripted_rng",
    "strike",
]


class Struck(NamedTuple):
    """What one scripted attack did.

    `parts_by_source` is the damage each source rolled, dice and flat, before
    any defence; `damage_dealt` is what the defender lost.
    """

    outcome: Outcome | None
    damage_dealt: int
    parts_by_source: Mapping[str, int]

    @property
    def total_damage(self) -> int:
        """Every source's damage summed, before any defence."""
        return sum(self.parts_by_source.values())


class _TallyDice(Dice):
    """Dice that add what they roll to their source's tally."""

    __slots__ = ("_source", "_tally")

    _source: str
    _tally: dict[str, int]

    def __init__(
        self, count: int, sides: int, source: str, tally: dict[str, int]
    ) -> None:
        super().__init__(count, sides)
        object.__setattr__(self, "_source", source)
        object.__setattr__(self, "_tally", tally)

    def doubled(self) -> Dice:
        return _TallyDice(self.count * 2, self.sides, self._source, self._tally)

    def roll(self, rng: Rng) -> int:
        total = Dice.roll(self, rng)
        self._tally[self._source] += total
        return total

    # A feature comparing its part's dice to a plain `Dice` must still match.
    def __eq__(self, other: object) -> bool:
        if isinstance(other, Dice):
            return (self.count, self.sides) == (other.count, other.sides)
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.count, self.sides))


class _TallyBag(DamageBag):
    """A `DamageBag` whose parts' dice report what they roll."""

    __slots__ = ("_tally",)

    def __init__(self, tally: dict[str, int]) -> None:
        super().__init__()
        self._tally = tally

    def add(
        self,
        *,
        dice: str | Dice | None = None,
        flat: int = 0,
        damage_type: DamageType | None = None,
    ) -> DamagePart:
        part = super().add(dice=dice, flat=flat, damage_type=damage_type)
        if part.dice is not None:
            dice_ = part.dice
            part = DamagePart(
                _TallyDice(dice_.count, dice_.sides, part.source, self._tally),
                part.flat,
                part.damage_type,
                part.source,
            )
            self._parts[-1] = part
        return part


class TallyContexts(FreshContexts):
    """Fresh contexts whose damage bags are kept and tallied."""

    __slots__ = ("bags", "tally")

    def __init__(self) -> None:
        super().__init__()
        self.bags: list[DamageBag] = []
        self.tally: defaultdict[str, int] = defaultdict(int)

    def bag(self) -> DamageBag:
        bag = _TallyBag(self.tally)
        self.bags.append(bag)
        return bag

    def parts_by_source(self) -> dict[str, int]:
        """Dice rolled plus flat added, per source, over every bag kept
        (`docs/decisions.md` § w3a)."""
        totals = defaultdict(int, self.tally)
        for bag in self.bags:
            for part in bag:
                totals[part.source] += part.flat
        return dict(totals)


ScriptedRngFactory = Callable[[Iterable[int]], ScriptedRng]
Strike = Callable[..., Struck]


@pytest.fixture
def scripted_rng() -> Iterator[ScriptedRngFactory]:
    """Hands out `ScriptedRng`s, and fails the test if any face is left over."""
    made: list[ScriptedRng] = []

    def make(faces: Iterable[int]) -> ScriptedRng:
        rng = ScriptedRng(faces)
        made.append(rng)
        return rng

    yield make
    for index, rng in enumerate(made):
        if not rng.exhausted:
            pytest.fail(
                f"scripted generator {index} has {rng.remaining} faces left over: "
                "the script and the unit of work disagree"
            )


@pytest.fixture
def strike(scripted_rng: ScriptedRngFactory) -> Strike:
    """`strike(attacker, defender, faces, **resolve_attack_kwargs)`: resolve one
    attack on `faces` and return what it did, damage attributed by source."""

    def resolve(
        attacker: Creature, defender: Creature, faces: Iterable[int], **kwargs: Any
    ) -> Struck:
        contexts = TallyContexts()
        result = resolve_attack(
            attacker, defender, rng=scripted_rng(faces), contexts=contexts, **kwargs
        )
        return Struck(result.outcome, result.damage_dealt, contexts.parts_by_source())

    return resolve
