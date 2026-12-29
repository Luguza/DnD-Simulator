"""The closed form against sums worked by hand and against every roll the
engine can make; the intervals against published tables.

`BLADE` is 2d6 + 3 at +7 against AC 15: a hit on 8 or more, 13/20 = 0.65, one in
20 of all a Critical Hit; 10 a hit and 17 a Critical Hit.
"""

import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from typing import Final

import pytest
from closed_form import PREDICTED, UNMEASURED, Line, Worth, given, p_fail, worth
from intervals import CONFIDENCE, Interval, student_t, t_quantile, wilson

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.engine.attack import resolve_attack
from dndsim.engine.saves import save_for_half, saving_throw
from dndsim.features.perturbation import (
    DEFENSIVE_KEYS,
    OFFENSIVE_KEYS,
    Halved,
    Minus,
    Perturbation,
    Reduced,
    Resistance,
)
from dndsim.hooks.contexts import Amount, AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, DamageShare, DamageType, SaveOutcome
from interaction_fixtures import (
    Flaming,
    Halves,
    Hindered,
    Reduces,
    Resists,
    Unseen,
    creature,
)
from weapon_fixtures import DAGGER

BLADE: Final = Line("a", "b", 7, 15, Dice(2, 6), 3, DamageType.SLASHING)
D4: Final = replace(BLADE, dice=Dice(1, 4), flat=0)
ADVANTAGE: Final = Perturbation(advantage=True)
DISADVANTAGE: Final = Perturbation(their_disadvantage=True)
RESISTANCE: Final = Perturbation(damage_taken=Resistance())


def summed(found: Worth) -> tuple[float, float, float]:
    """Its mean damage, how often it hits, and how often critically."""
    return found.damage, found.hit, found.critical


def near(damage: float, hit: float, critical: float) -> object:
    return pytest.approx((damage, hit, critical), abs=1e-12)


# --- an attack, by hand -----------------------------------------------------------


def test_an_attack() -> None:
    # 0.65 * 10 + 0.05 * 7 = 6.85; a hit is then worth 6.85 / 0.65.
    found = worth(BLADE)
    assert summed(found) == near(6.85, 0.65, 0.05)
    assert found.per_hit == pytest.approx(6.85 / 0.65)


@pytest.mark.parametrize(
    ("armour_class", "damage", "hit"),
    [
        # Needs a 23, and a 20 hits: 0.05 * 17.
        (30, 0.85, 0.05),
        # Needs a -5, and a 1 misses: 0.95 * 10 + 0.05 * 7.
        (2, 9.85, 0.95),
    ],
)
def test_a_1_misses_and_a_20_hits(armour_class: int, damage: float, hit: float) -> None:
    assert summed(worth(replace(BLADE, armour_class=armour_class))) == near(
        damage, hit, 0.05
    )


def test_advantage_and_disadvantage() -> None:
    # 1 - 0.35^2 = 0.8775 and 1 - 0.95^2 = 0.0975; 8.775 + 0.0975 * 7.
    advantage = near(9.4575, 0.8775, 0.0975)
    assert summed(worth(BLADE, [ADVANTAGE])) == advantage
    assert summed(worth(BLADE, (), [Perturbation(advantage_against=True)])) == advantage
    # 0.65^2 = 0.4225 and 0.05^2 = 0.0025; 4.225 + 0.0025 * 7.
    disadvantage = near(4.2425, 0.4225, 0.0025)
    assert summed(worth(BLADE, [DISADVANTAGE], foes=True)) == disadvantage
    assert summed(worth(BLADE, (), [DISADVANTAGE], foes=True)) == disadvantage


def test_edges_cancel_and_do_not_add_up() -> None:
    against = Perturbation(advantage_against=True)
    assert worth(BLADE, [ADVANTAGE], [against]) == worth(BLADE, [ADVANTAGE])
    # One Disadvantage undoes any number of them.
    assert worth(BLADE, [ADVANTAGE], [against, DISADVANTAGE], foes=True) == worth(BLADE)


def test_their_disadvantage_is_not_on_our_own_attacks() -> None:
    assert worth(BLADE, [DISADVANTAGE]) == worth(BLADE)
    assert worth(BLADE, (), [DISADVANTAGE]) == worth(BLADE)


@pytest.mark.parametrize(
    ("attacker", "defender", "hit"),
    [
        # Needs 6; needs 10.
        ([Perturbation(to_hit=2)], [], 0.75),
        ([], [Perturbation(target_ac=2)], 0.55),
        # Needs 7, 6, 5 or 4: 14, 15, 16 or 17 in 20.
        ([Perturbation(to_hit=Amount("1d4"))], [], 0.775),
        ([], [Perturbation(target_ac=Minus(Amount("1d4")))], 0.775),
        # Needs 9, 10, 11 or 12: 12, 11, 10 or 9 in 20.
        ([Perturbation(to_hit=Minus(Amount("1d4")))], [], 0.525),
        ([], [Perturbation(target_ac=Amount("1d4"))], 0.525),
        # 1d4 + 1 off: 13, 14, 15, 16 less a hit; 11, 10, 9 or 8 in 20.
        ([Perturbation(to_hit=Minus(Amount("1d4", flat=1)))], [], 0.475),
        # Both: needs 8 again.
        ([Perturbation(to_hit=2)], [Perturbation(target_ac=2)], 0.65),
    ],
)
def test_what_is_added_to_the_roll_and_to_the_armour_class(
    attacker: list[Perturbation], defender: list[Perturbation], hit: float
) -> None:
    assert summed(worth(BLADE, attacker, defender)) == near(10 * hit + 0.35, hit, 0.05)


def test_a_critical_hit_comes_early_and_still_has_to_hit() -> None:
    # 18, 19 and 20: 6.5 + 0.15 * 7.
    keen = [Perturbation(crit_range=18)]
    assert summed(worth(BLADE, keen)) == near(7.55, 0.65, 0.15)
    # At AC 26 a 19 hits and an 18 does not: 0.10 * 17.
    assert summed(worth(replace(BLADE, armour_class=26), keen)) == near(1.7, 0.10, 0.10)
    # The lower of two.
    assert worth(BLADE, [Perturbation(crit_range=19), *keen]) == worth(BLADE, keen)


@pytest.mark.parametrize(
    ("extra", "damage"),
    [
        # 0.60 * (10 + 5.5) + 0.05 * (17 + 9): the dice double, the 2 does not.
        (Amount("1d6", flat=2), 10.6),
        # 0.65 * 2 more.
        (2, 8.15),
        # 0.60 * (10 - 2.5) + 0.05 * (17 - 5), and the one Critical Hit in
        # 6^4 * 4^2 that is 7 - 8 deals 0 and not -1.
        (Minus(Amount("1d4")), 5.1 + 0.05 / (6**4 * 4**2)),
    ],
)
def test_what_is_added_to_a_hit(extra: int | Amount | Minus, damage: float) -> None:
    found = worth(BLADE, [Perturbation(damage_per_hit=extra)])
    assert summed(found) == near(damage, 0.65, 0.05)


# --- damage taken, face by face ---------------------------------------------------


@pytest.mark.parametrize(
    ("taken", "damage"),
    [
        # 1d4 halved is 0, 1, 1, 2: 1. 2d4, of 2 to 8 in 1, 2, 3, 4, 3, 2 and 1
        # ways of 16, halved is 1, 1, 2, 2, 3, 3, 4: 36 / 16 = 2.25.
        ([Resistance()], 0.60 * 1 + 0.05 * 2.25),
        ([Halved()], 0.60 * 1 + 0.05 * 2.25),
        ([Resistance(), Resistance()], 0.60 * 1 + 0.05 * 2.25),
        ([Resistance(frozenset({DamageType.FIRE}))], 0.65 * 2.5 + 0.05 * 2.5),
        # 3 off 1d4 is 0, 0, 0, 1; off 2d4 it is 0, 0, 1, 2, 3, 4, 5: 33 / 16.
        ([Reduced(Amount(flat=3))], 0.60 * 0.25 + 0.05 * 33 / 16),
        (
            [Reduced(Amount(flat=3), frozenset({DamageType.FIRE}))],
            0.65 * 2.5 + 0.05 * 2.5,
        ),
        # 1 off, then half, then half again: 0, 0, 0, 0 of 1d4, and of 2d4, 1 to
        # 7, 0, 0, 0, 1, 1, 1, 1: 10 / 16.
        ([Resistance(), Halved(), Reduced(Amount(flat=1))], 0.05 * 10 / 16),
    ],
)
def test_defences_round_each_face_down(
    taken: list[Resistance | Halved | Reduced], damage: float
) -> None:
    defender = [Perturbation(damage_taken=less) for less in taken]
    assert summed(worth(D4, (), defender)) == near(damage, 0.65, 0.05)


# --- a save -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("bonus", "dc", "changed", "fails"),
    [
        # 13 or less on the die; 12 or less.
        (-1, 13, (), 0.65),
        (0, 13, (), 0.60),
        # A 1 decides nothing, and neither does a 20.
        (5, 6, (), 0.0),
        (-6, 15, (), 1.0),
        # 11, 10, 9 or 8 of 20, and 13, 14, 15 or 16.
        (0, 13, (Amount("1d4"),), 0.475),
        (0, 13, (Minus(Amount("1d4")),), 0.725),
        (0, 13, (2, -1), 0.55),
    ],
)
def test_how_often_a_save_fails(
    bonus: int, dc: int, changed: Sequence[int | Amount | Minus], fails: float
) -> None:
    assert p_fail(bonus, dc, changed) == pytest.approx(fails, abs=1e-12)


def test_what_rides_an_attack_is_added_as_it_comes_out() -> None:
    """0.35 * 1 + 0.60 * (10 + 2) + 0.05 * (17 + 3) = 8.55."""
    ridden = worth(replace(BLADE, riders=(1.0, 2.0, 3.0)))
    assert ridden.damage == pytest.approx(8.55)


def test_an_attack_whose_roll_is_known() -> None:
    """7 and +7 is 14, one short of AC 15."""
    miss = (7, 14)
    assert given(BLADE, miss, ((), ())) == pytest.approx(0.0)
    assert given(
        BLADE, miss, ((), ()), ([Perturbation(to_hit=1)], ())
    ) == pytest.approx(10.0)
    # A d4 always makes it; one less d4 on a 17 misses on 3 or 4.
    d4 = Amount("1d4")
    assert given(
        BLADE, miss, ((), ()), ([Perturbation(to_hit=d4)], ())
    ) == pytest.approx(10.0)
    hit = (10, 17)
    assert given(
        BLADE, hit, ((), ()), ((), [Perturbation(target_ac=d4)])
    ) == pytest.approx(5.0)
    # A 1 stays a miss and a 20 a Critical Hit.
    assert given(
        BLADE, (1, 8), ((), ()), ([Perturbation(to_hit=9)], ())
    ) == pytest.approx(0.0)
    assert given(
        BLADE, (20, 27), ((), ()), ((), [Perturbation(target_ac=99)])
    ) == pytest.approx(17.0)
    # A second die beside the 7: 8 to 19 hit for 10, and a 20 for 17.
    helped = given(BLADE, miss, ((), ()), ([ADVANTAGE], ()))
    assert helped == pytest.approx((12 * 10 + 17) / 20)


def test_a_save_for_half() -> None:
    # 2d4 + 1 is 3 to 9, 6 on average, and halved 1, 2, 2, 3, 3, 4, 4:
    # (1 + 4 + 6 + 12 + 9 + 8 + 4) / 16 = 2.75. DC 13 at +2 fails on 10 or less.
    save = replace(BLADE, armour_class=13, dice=Dice(2, 4), flat=1, save_bonus=2)
    assert summed(worth(save)) == near(0.5 * 6 + 0.5 * 2.75, 0.5, 0.0)
    # +4 more fails on 6 or less.
    helped = worth(save, (), [Perturbation(target_save=4)])
    assert summed(helped) == near(0.3 * 6 + 0.7 * 2.75, 0.3, 0.0)
    # Resistance after it: 1, 2, 2, 3, 3, 4, 4 failed, and saved 0, 1, 1, 1, 1,
    # 2, 2: (2 + 3 + 4 + 3 + 4 + 2) / 16.
    resisted = worth(save, (), [RESISTANCE])
    assert summed(resisted) == near(0.5 * 2.75 + 0.5 * 18 / 16, 0.5, 0.0)


def test_every_key_is_predicted_or_says_why_not() -> None:
    assert PREDICTED.isdisjoint(UNMEASURED)
    assert PREDICTED | UNMEASURED.keys() == {*OFFENSIVE_KEYS, *DEFENSIVE_KEYS}
    assert all(UNMEASURED.values())


# --- the engine, over every roll it can make --------------------------------------


class EveryRoll:
    """Dice that come up each way they can, a way at a time."""

    def __init__(self) -> None:
        self._faces: list[int] = []
        self._sides: list[int] = []
        self._rolled = 0

    def roll(self, sides: int) -> int:
        if self._rolled == len(self._faces):
            self._faces.append(1)
            self._sides.append(sides)
        self._rolled += 1
        return self._faces[self._rolled - 1]

    def total(self, count: int, sides: int) -> int:
        return sum(self.roll(sides) for _ in range(count))

    def ways(self) -> Iterator[None]:
        """Once for each way; `chance` is then how likely it was."""
        while True:
            self._rolled = 0
            yield
            while self._faces and self._faces[-1] == self._sides[-1]:
                self._faces.pop()
                self._sides.pop()
            if not self._faces:
                return
            self._faces[-1] += 1

    @property
    def chance(self) -> float:
        return 1 / math.prod(self._sides)


class Bent(HookSource):
    """1d4 on its owner's attack rolls, and 1d4 on its Armor Class."""

    __slots__ = ()

    ID = "test.stat_bent"

    @hook("on_declare_attack")
    def add(self, ctx: AttackDeclaredContext) -> R:
        ctx.bonus.add(dice="1d4")
        return R.APPLIED

    @hook("on_incoming_attack_declared")
    def ward(self, ctx: AttackDeclaredContext) -> R:
        ctx.ac_bonus.add(dice="1d4")
        return R.APPLIED


Setup = Callable[[Creature, Creature], None]


def _keen(attacker: Creature, defender: Creature) -> None:
    attacker.crit_threshold = 18


def _both_edges(attacker: Creature, defender: Creature) -> None:
    attacker.attach(Unseen(attacker))
    attacker.attach(Hindered(attacker))


def _halves_and_resists(attacker: Creature, defender: Creature) -> None:
    defender.attach(Resists(defender, DamageType.PIERCING))
    defender.attach(Halves(defender))
    defender.attach(Reduces(defender, 2))


@pytest.mark.parametrize(
    ("setup", "ours", "theirs"),
    [
        (lambda a, d: None, [], []),
        (lambda a, d: a.attach(Unseen(a)), [ADVANTAGE], []),
        (lambda a, d: a.attach(Hindered(a)), [DISADVANTAGE], []),
        (_both_edges, [ADVANTAGE, DISADVANTAGE], []),
        (_keen, [Perturbation(crit_range=18)], []),
        (
            lambda a, d: a.attach(Flaming(a)),
            [Perturbation(damage_per_hit=Amount("1d6"))],
            [],
        ),
        (lambda a, d: a.attach(Bent(a)), [Perturbation(to_hit=Amount("1d4"))], []),
        (lambda a, d: d.attach(Bent(d)), [], [Perturbation(target_ac=Amount("1d4"))]),
        (
            lambda a, d: d.attach(Resists(d, DamageType.PIERCING)),
            [],
            [RESISTANCE],
        ),
        (
            _halves_and_resists,
            [],
            [
                RESISTANCE,
                Perturbation(damage_taken=Halved()),
                Perturbation(damage_taken=Reduced(Amount(flat=2))),
            ],
        ),
    ],
    ids=[
        "plain",
        "advantage",
        "disadvantage",
        "both_edges",
        "crit_range",
        "damage_per_hit",
        "to_hit",
        "target_ac",
        "resistance",
        "every_defence",
    ],
)
def test_an_attack_is_worth_what_the_engine_resolves(
    setup: Setup, ours: list[Perturbation], theirs: list[Perturbation]
) -> None:
    """A dagger at +7 for 1d4 + 4, Strength 18 at level 5, against AC 15."""
    attacker = creature("Attacker", strength=18, weapon=DAGGER)
    defender = creature("Defender", cell=1, hp=10**6)
    setup(attacker, defender)
    rng = EveryRoll()
    damage = hit = critical = 0.0
    for _ in rng.ways():
        result = resolve_attack(attacker, defender, rng=rng)
        damage += rng.chance * result.damage_dealt
        assert result.outcome is not None
        hit += rng.chance * result.outcome.is_hit
        critical += rng.chance * result.outcome.is_critical
    line = Line("a", "b", 7, 15, Dice(1, 4), 4, DamageType.PIERCING)
    assert summed(worth(line, ours, theirs, foes=True)) == pytest.approx(
        (damage, hit, critical), abs=1e-9
    )


def test_a_save_is_worth_what_the_engine_resolves() -> None:
    """2d4 + 1 Piercing, Resistance to it, and a Dexterity save at +3, DC 15."""
    defender = creature("Defender", dexterity=16, hp=10**6)
    defender.attach(Resists(defender, DamageType.PIERCING))
    rng = EveryRoll()
    damage = failed = 0.0
    for _ in rng.ways():
        save = saving_throw(defender, ability=Ability.DEXTERITY, dc=15, rng=rng)
        fails = save.outcome is SaveOutcome.FAILURE
        dealt = save_for_half(
            defender,
            {DamageType.PIERCING: Dice(2, 4).roll(rng) + 1},
            rng=rng,
            share=DamageShare.ALL if fails else DamageShare.HALF,
        )
        damage += rng.chance * dealt
        failed += rng.chance * fails
    line = Line("a", "b", 0, 15, Dice(2, 4), 1, DamageType.PIERCING, save_bonus=3)
    assert summed(worth(line, (), [RESISTANCE])) == pytest.approx(
        (damage, failed, 0.0), abs=1e-9
    )


# --- the intervals ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("hits", "trials", "low", "high"),
    [
        # Newcombe (1998), Statistics in Medicine 17, table I, method 3.
        (81, 263, 0.2553, 0.3662),
        (15, 148, 0.0624, 0.1605),
        (0, 20, 0.0, 0.1611),
        (1, 29, 0.0061, 0.1718),
    ],
)
def test_wilsons_interval_is_the_published_one(
    hits: int, trials: int, low: float, high: float
) -> None:
    found = wilson(hits, trials, 0.95)
    assert found.value == hits / trials
    assert found.low == pytest.approx(low, abs=5e-5)
    assert found.high == pytest.approx(high, abs=5e-5)


def test_a_rate_of_no_trials_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one trial"):
        wilson(0, 0)


@pytest.mark.parametrize(
    ("freedom", "confidence", "quantile"),
    [
        # The t table every textbook prints, by degrees of freedom, two-sided.
        (30, 0.95, 2.042),
        (40, 0.95, 2.021),
        (60, 0.95, 2.000),
        (120, 0.95, 1.980),
        (30, 0.99, 2.750),
        (60, 0.99, 2.660),
        (30, 0.999, 3.646),
        (40, 0.999, 3.551),
        (60, 0.999, 3.460),
        (120, 0.999, 3.373),
    ],
)
def test_students_quantile_is_the_published_one(
    freedom: int, confidence: float, quantile: float
) -> None:
    assert t_quantile(freedom, confidence) == pytest.approx(quantile, abs=6e-4)


@pytest.mark.parametrize("freedom", [30, 39, 100, 1666])
def test_students_quantile_leaves_out_what_it_says(freedom: int) -> None:
    """At `CONFIDENCE`, which no table prints: Simpson's rule over the density
    between the quantile and its negative, to a hundredth of what is left."""
    t = t_quantile(freedom)
    log_scale = math.lgamma((freedom + 1) / 2) - math.lgamma(freedom / 2)
    scale = math.exp(log_scale) / math.sqrt(freedom * math.pi)

    def density(x: float) -> float:
        return scale * math.pow(1 + x * x / freedom, -(freedom + 1) / 2)

    steps = 2000
    width = t / steps
    inside = density(0) + density(t)
    inside += sum((4 if i % 2 else 2) * density(i * width) for i in range(1, steps))
    outside = 1 - 2 * inside * width / 3
    assert outside == pytest.approx(1 - CONFIDENCE, rel=0.01)


def test_too_few_degrees_of_freedom_are_refused() -> None:
    with pytest.raises(ValueError, match="30 degrees of freedom, got 29"):
        t_quantile(29)
    with pytest.raises(ValueError, match="got 29"):
        student_t([0.0, 1.0] * 15)


def test_the_interval_of_a_mean() -> None:
    # 16 each of 0 and 2: mean 1, variance 32 / 31, so a standard error of
    # sqrt(32 / 31 / 32) = 1 / sqrt(31) = 0.17961. By the table's 2.0395 at 31
    # degrees of freedom the half-width is 0.36631.
    found = student_t([0.0, 2.0] * 16, 0.95)
    assert found.value == 1.0
    assert found.half_width == pytest.approx(0.36631, abs=1e-4)
    assert found.low == pytest.approx(1 - 0.36631, abs=1e-4)


def test_an_interval_holds_its_ends_and_nothing_past_them() -> None:
    interval = Interval(2.0, 1.0, 4.0)
    assert interval.half_width == 1.5
    assert interval.holds(1.0) and interval.holds(4.0)
    assert not interval.holds(0.999) and not interval.holds(4.001)
