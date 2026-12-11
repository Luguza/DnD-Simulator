"""The golden harness itself: `strike`, `parts_by_source`, and the script that
must be consumed whole.

The attacker swings a greatsword at natural + 4 (Strength 18) + 3 (proficiency
at level 5) for 2d6 + 4 slashing against AC 15 (XPHB "Attack Rolls", "Damage
Rolls", "Critical Hits").
"""

from pathlib import Path
from types import MappingProxyType
from typing import Final

import pytest

from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock
from dndsim.hooks.contexts import HitContext, MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, Outcome
from golden_harness import Strike
from weapon_fixtures import GREATSWORD

pytest_plugins = ("pytester",)

WEAPON: Final = "engine.attack"
"""The source the engine stamps the weapon's own damage with."""


class Rider(HookSource):
    """3d6 on a hit, as Sneak Attack adds it."""

    __slots__ = ()

    ID = "test.rider"

    @hook("on_hit")
    def hit(self, ctx: HitContext) -> R:
        ctx.damage.add(dice="3d6")
        return R.APPLIED


class Graze(HookSource):
    """2 flat on a miss."""

    __slots__ = ()

    ID = "test.graze"

    @hook("on_miss")
    def miss(self, ctx: MissContext) -> R:
        ctx.damage.add(flat=2)
        return R.APPLIED


def fighter() -> Creature:
    scores = dict.fromkeys(Ability, 10) | {Ability.STRENGTH: 18}
    return Creature(
        name="Fighter",
        stats=StatBlock(abilities=MappingProxyType(scores), max_hp=44, level=5),
        position=Cell(0, 0),
        weapon=GREATSWORD,
    )


def dummy() -> Creature:
    return Creature(
        name="Dummy",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)), max_hp=40
        ),
        position=Cell(1, 0),
        armour=Armour.natural(15),
    )


def test_a_hit_attributes_each_part_to_its_source(strike: Strike) -> None:
    attacker = fighter()
    attacker.attach(Rider(attacker))
    # 10 + 7 = 17 hits; greatsword 3 + 4 + 4 = 11; rider 4 + 5 + 6 = 15.
    struck = strike(attacker, dummy(), [10, 3, 4, 4, 5, 6])
    assert struck.outcome is Outcome.HIT
    assert struck.parts_by_source == {WEAPON: 11, "test.rider": 15}
    assert struck.total_damage == 26
    assert struck.damage_dealt == 26


def test_a_critical_hit_doubles_each_sources_dice_and_not_its_flat(
    strike: Strike,
) -> None:
    attacker = fighter()
    attacker.attach(Rider(attacker))
    # Greatsword 4d6 of 1 + 1 + 1 + 1 = 4, + 4 = 8; rider 6d6 of 1s = 6.
    struck = strike(attacker, dummy(), [20] + [1] * 10)
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 8, "test.rider": 6}


def test_damage_on_a_miss_is_attributed_too(strike: Strike) -> None:
    attacker = fighter()
    attacker.attach(Graze(attacker))
    # 3 + 7 = 10 misses AC 15; the graze adds 2 and rolls nothing.
    struck = strike(attacker, dummy(), [3])
    assert struck.outcome is Outcome.MISS
    assert struck.parts_by_source == {"test.graze": 2}
    assert struck.damage_dealt == 2


def test_a_miss_with_nothing_added_attributes_nothing(strike: Strike) -> None:
    struck = strike(fighter(), dummy(), [3])
    assert struck == (Outcome.MISS, 0, {})


def test_a_face_left_over_fails_the_test(pytester: pytest.Pytester) -> None:
    pytester.makeconftest((Path(__file__).parents[1] / "conftest.py").read_text())
    pytester.makepyfile(
        """
        def test_leftover(scripted_rng):
            scripted_rng([4, 5]).roll(6)
        """
    )
    result = pytester.runpytest("-p", "no:cacheprovider")
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(["*generator 0 has 1 faces left over*"])


def test_no_golden_draws_seeded_dice() -> None:
    seeded = "Mersenne" + "Rng"
    tests = Path(__file__).parents[1]
    scripted = [*tests.glob("golden/*.py"), *tests.glob("interaction/*.py")]
    assert [p.name for p in scripted if seeded in p.read_text()] == []
