"""Uncanny Dodge (XPHB 129): a Reaction that halves a hit's damage, rounding
down, when the owner's policy takes it.

The attacker swings a greatsword at Strength 18 (+4) and proficiency +3 for
2d6 + 4 slashing; the Rogue has AC 15 and 40 hit points.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final

from dndsim.conditions.blinded import Blinded
from dndsim.conditions.invisible import Invisible
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Armour, StatBlock
from dndsim.engine.damage import resolve_damage
from dndsim.features.classes.rogue.uncanny_dodge import UncannyDodge
from dndsim.hooks.contexts import NO_CHOICES, Context, MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, ActionCost, DamageType, Outcome
from golden_harness import Strike
from weapon_fixtures import GREATSWORD

GATE: Final = UncannyDodge.ID


class Policy:
    """Answers every gate the same way, and records what it was asked."""

    def __init__(self, *, allows: bool) -> None:
        self.takes = allows
        self.asked: list[str] = []

    def answer(
        self, gate_id: str, source: HookSource, ctx: Context
    ) -> Mapping[str, Any] | None:
        self.asked.append(gate_id)
        return NO_CHOICES if self.takes else None


class Graze(HookSource):
    """5 flat on a miss."""

    __slots__ = ()

    ID = "test.graze"

    @hook("on_miss")
    def miss(self, ctx: MissContext) -> R:
        ctx.damage.add(flat=5)
        return R.APPLIED


def fighter() -> Creature:
    scores = dict.fromkeys(Ability, 10) | {Ability.STRENGTH: 18}
    return Creature(
        name="Fighter",
        stats=StatBlock(abilities=MappingProxyType(scores), max_hp=44, level=5),
        position=Cell(0, 0),
        weapon=GREATSWORD,
    )


def rogue(policy: Policy) -> Creature:
    creature = Creature(
        name="Rogue",
        stats=StatBlock(
            abilities=MappingProxyType(dict.fromkeys(Ability, 10)),
            max_hp=40,
            level=5,
        ),
        position=Cell(1, 0),
        armour=Armour.natural(15),
    )
    creature.dispatcher.bind(gate=policy)
    creature.attach(UncannyDodge(creature))
    return creature


def test_a_dodged_hit_is_halved_rounding_down(strike: Strike) -> None:
    policy = Policy(allows=True)
    target = rogue(policy)
    # 10 + 7 = 17 hits; 3 + 4 + 4 = 11, halved and rounded down: 5.
    struck = strike(fighter(), target, [10, 3, 4])
    assert struck.outcome is Outcome.HIT
    assert struck.total_damage == 11
    assert struck.damage_dealt == 5
    assert target.hp == 35
    assert GATE in policy.asked
    assert not target.economy.can_spend(ActionCost.REACTION)


def test_a_critical_hit_is_halved_too(strike: Strike) -> None:
    target = rogue(Policy(allows=True))
    # 4d6 of 3s = 12, + 4 = 16, halved: 8.
    struck = strike(fighter(), target, [20, 3, 3, 3, 3])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.damage_dealt == 8


def test_a_refused_gate_takes_the_hit_whole(strike: Strike) -> None:
    target = rogue(Policy(allows=False))
    # 11 taken whole, and the Reaction kept.
    struck = strike(fighter(), target, [10, 3, 4])
    assert struck.damage_dealt == 11
    assert target.economy.can_spend(ActionCost.REACTION)


def test_without_a_reaction_the_hit_is_taken_whole(strike: Strike) -> None:
    # 3 + 4 + 4 = 11, not halved.
    target = rogue(Policy(allows=True))
    target.economy.spend(ActionCost.REACTION)
    struck = strike(fighter(), target, [10, 3, 4])
    assert struck.damage_dealt == 11


def test_one_reaction_dodges_one_hit(strike: Strike) -> None:
    attacker, target = fighter(), rogue(Policy(allows=True))
    # 11 halved to 5, then the next 11 taken whole.
    assert strike(attacker, target, [10, 3, 4]).damage_dealt == 5
    assert strike(attacker, target, [10, 3, 4]).damage_dealt == 11
    assert target.hp == 40 - 5 - 11


def test_a_misss_damage_is_not_dodged(strike: Strike) -> None:
    attacker, target = fighter(), rogue(Policy(allows=True))
    attacker.attach(Graze(attacker))
    # 3 + 7 = 10 misses; the 5 a miss deals is no hit's, so not halved.
    struck = strike(attacker, target, [3])
    assert struck.outcome is Outcome.MISS
    assert struck.damage_dealt == 5
    assert target.economy.can_spend(ActionCost.REACTION)


def test_damage_that_is_no_attacks_hit_is_not_dodged() -> None:
    # All 9, not halved.
    attacker, target = fighter(), rogue(Policy(allows=True))
    taken = resolve_damage(
        target, {DamageType.FIRE: 9}, rng=ScriptedRng([]), attacker=attacker
    )
    assert taken == 9
    assert target.economy.can_spend(ActionCost.REACTION)


def test_after_a_refused_dodge_later_damage_is_not_dodged(strike: Strike) -> None:
    policy = Policy(allows=False)
    attacker, target = fighter(), rogue(policy)
    assert strike(attacker, target, [10, 3, 4]).damage_dealt == 11
    policy.takes = True
    # The hit has landed; 9 fire from the same attacker afterwards is not it.
    taken = resolve_damage(
        target, {DamageType.FIRE: 9}, rng=ScriptedRng([]), attacker=attacker
    )
    assert taken == 9
    assert target.economy.can_spend(ActionCost.REACTION)


def test_an_attacker_it_cannot_see_is_not_dodged(strike: Strike) -> None:
    policy = Policy(allows=True)
    attacker, target = fighter(), rogue(policy)
    attacker.effects.apply(Invisible(attacker))
    # Advantage: max(2, 10) + 7 = 17 hits; 3 + 4 + 4 = 11, taken whole.
    struck = strike(attacker, target, [2, 10, 3, 4])
    assert struck.damage_dealt == 11
    assert target.economy.can_spend(ActionCost.REACTION)


def test_a_blinded_rogue_dodges_nothing(strike: Strike) -> None:
    target = rogue(Policy(allows=True))
    target.effects.apply(Blinded(target))
    # Attacks on it have Advantage: max(2, 10) + 7 = 17 hits; 11 taken whole.
    struck = strike(fighter(), target, [2, 10, 3, 4])
    assert struck.damage_dealt == 11
    assert target.economy.can_spend(ActionCost.REACTION)


def test_an_invisible_attacker_it_sees_is_dodged(strike: Strike) -> None:
    attacker, target = fighter(), rogue(Policy(allows=True))
    attacker.effects.apply(Invisible(attacker))
    target.sees_invisible_ft = 5
    # Seen, so no Advantage: 10 + 7 = 17 hits; 11 halved to 5.
    struck = strike(attacker, target, [10, 3, 4])
    assert struck.damage_dealt == 5
    assert not target.economy.can_spend(ActionCost.REACTION)
