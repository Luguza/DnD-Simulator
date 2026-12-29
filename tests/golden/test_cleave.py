"""Cleave (XPHB 214): "If you hit a creature with a melee attack roll using this
weapon, you can make a melee attack roll with the weapon against a second creature
within 5 feet of the first that is also within your reach. On a hit, the second
creature takes the weapon's damage, but don't add your ability modifier to that
damage unless that modifier is negative. You can make this extra attack only once
per turn."

The hero has Strength 16: a halberd, with a reach of 10 feet, at +6 for 1d10 + 3
against AC 15, so an 8 misses and a 9 hits. What the extra attack rolls is on the
world's dice.
"""

import pytest
from mastery_fixtures import FOES, HERO, at, fighter, give, seated

from dndsim.core.timeline import TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.mastery.cleave import Cleave
from dndsim.features.mastery.cleaving import Cleaving
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.hooks.source import HookSource
from golden_harness import ScriptedRngFactory, Strike
from weapon_fixtures import HALBERD


class Untouchable(HookSource):
    """Nobody can attack its owner."""

    ID = "test.untouchable"

    @hook("on_incoming_attack_declared", phase=Phase.EARLY)
    def refuse(self, ctx: AttackDeclaredContext) -> R:
        ctx.veto(self.ID)
        return R.APPLIED


def fight(
    scripted_rng: ScriptedRngFactory,
    *extra: int,
    cells: tuple[int, ...] = (1, 2),
    strength: int = 16,
    masters: bool = True,
    declines: bool = False,
    **chosen: str,
) -> tuple[World, Creature, list[Creature]]:
    """The hero at 0 and a foe at each of `cells`."""
    hero = fighter("Hero", HALBERD, seat=HERO, strength=strength, masters=masters)
    foes = [fighter(f"Foe {cell}", cell=cell) for cell in cells]
    world = seated([hero], foes, scripted_rng(extra))
    give(hero, world, Cleave, declines=declines, **chosen)
    return world, hero, foes


def test_a_hit_is_an_attack_on_a_second_creature_without_the_modifier(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    _, hero, (first, second) = fight(scripted_rng, 9, 4)
    # 5 + 3 = 8, then 4 alone.
    assert strike(hero, first, [9, 5]).damage_dealt == 8
    assert (first.hp, second.hp) == (60 - 8, 60 - 4)
    # The next attack, on either, is a whole one, and the turn's Cleave is spent.
    assert strike(hero, second, [9, 5]).damage_dealt == 8
    assert (first.hp, second.hp) == (60 - 8, 60 - 4 - 8)


def test_a_critical_extra_attack_doubles_the_die(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    _, hero, (first, second) = fight(scripted_rng, 20, 4, 5)
    strike(hero, first, [9, 5])
    # 2d10 without the modifier: 4 + 5 = 9.
    assert second.hp == 60 - 9


def test_a_negative_modifier_is_added(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    # Strength 8: +3 - 1 = +2, and Disadvantage with a Heavy weapon.
    _, hero, (first, second) = fight(scripted_rng, 13, 14, 5, strength=8)
    # 13 + 2 = 15 hits; 5 - 1 = 4, twice.
    assert strike(hero, first, [13, 14, 5]).damage_dealt == 4
    assert second.hp == 60 - 4


def test_a_missed_extra_attack_leaves_the_next_one_whole(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    _, hero, (first, second) = fight(scripted_rng, 8)
    strike(hero, first, [9, 5])
    # 8 + 6 = 14 misses; the next attack deals 5 + 3 = 8.
    assert second.hp == 60
    assert strike(hero, second, [9, 5]).damage_dealt == 8


def test_a_prevented_extra_attack_leaves_the_next_one_whole(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    _, hero, (first, second) = fight(scripted_rng)
    shield = Untouchable(second)
    second.attach(shield)
    strike(hero, first, [9, 5])
    second.detach(shield)
    # 5 + 3 = 8.
    assert strike(hero, second, [9, 5]).damage_dealt == 8


def test_a_mark_whose_attack_was_never_made_touches_no_other(strike: Strike) -> None:
    hero = fighter("Hero", HALBERD, seat=HERO, strength=16)
    first, second = fighter("One", cell=1), fighter("Two", cell=2)
    world = seated([hero], [first, second])
    hero.effects.apply(Cleaving(hero, second, HALBERD))
    # Each is 5 + 3 = 8.
    assert strike(hero, first, [9, 5]).damage_dealt == 8
    assert strike(hero, second, [9, 5]).damage_dealt == 8
    # One of the Attack action is not the extra one, whomever it is on.
    hero.effects.apply(Cleaving(hero, second, HALBERD))
    assert strike(hero, second, [9, 5], attack_action=True).damage_dealt == 8
    hero.effects.apply(Cleaving(hero, second, HALBERD))
    at(world, 1, HERO, TurnPhase.END)
    assert len(hero.effects) == 0


def test_once_per_turn_and_again_on_the_next_creature_s(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    # The two extra attacks deal 4 and 6, without the modifier.
    world, hero, (first, second) = fight(scripted_rng, 9, 4, 9, 6)
    strike(hero, first, [9, 5])
    strike(hero, first, [9, 5])
    assert second.hp == 60 - 4
    at(world, 1, FOES)
    strike(hero, first, [9, 5])
    assert second.hp == 60 - 4 - 6


@pytest.mark.parametrize(
    ("cells", "left"), [((1,), [52]), ((-1, 1), [52, 60]), ((2, 3), [52, 60])]
)
def test_nobody_both_beside_the_first_and_within_reach(
    strike: Strike,
    scripted_rng: ScriptedRngFactory,
    cells: tuple[int, ...],
    left: list[int],
) -> None:
    # Alone; 10 feet from the first; 15 feet from the hero. The first loses 5 + 3,
    # and nobody else anything.
    _, hero, foes = fight(scripted_rng, cells=cells)
    strike(hero, foes[0], [9, 5])
    assert [foe.hp for foe in foes] == left


def test_the_policy_says_whom(strike: Strike, scripted_rng: ScriptedRngFactory) -> None:
    _, hero, (near, first, far) = fight(
        scripted_rng, 9, 4, cells=(1, 2, 1), second="lowest_hp of enemies"
    )
    far.hp = 30
    # The one with fewest hit points loses 4, without the modifier.
    strike(hero, first, [9, 5])
    assert (near.hp, far.hp) == (60, 30 - 4)


def test_no_cleave_on_a_miss_unmastered_or_not_wanted(
    strike: Strike, scripted_rng: ScriptedRngFactory
) -> None:
    _, hero, (first, second) = fight(scripted_rng)
    # 8 + 6 = 14 misses.
    strike(hero, first, [8])
    assert second.hp == 60
    _, hero, (first, second) = fight(scripted_rng, masters=False)
    strike(hero, first, [9, 5])
    assert second.hp == 60
    _, hero, (first, second) = fight(scripted_rng, declines=True)
    strike(hero, first, [9, 5])
    assert second.hp == 60
