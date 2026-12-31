"""Homing Strikes (XPHB 136): "If you make an attack roll with your Psychic Blade and
miss the target, you can roll one Psionic Energy Die and add the number rolled to the
attack roll. If this causes the attack to hit, the die is expended."

The Soulknife is level 9 with eight d8s and Dexterity 16: +3, proficiency +4, so a
blade is +7 for 1d6 + 3 against AC 15. The Psionic Energy Die is rolled right after
the d20.
"""

import pytest

from dndsim.apl.apl import Entry
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.features.classes.rogue.soulknife.homing_strikes import HomingStrikes
from dndsim.features.classes.rogue.soulknife.psionic_power import ENERGY
from dndsim.features.classes.rogue.soulknife.psychic_blades import PsychicBlades
from dndsim.features.mastery.vex import Vex
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount, AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from soulknife_fixtures import ALLIES, blade, dice, fight, one, soulknife, take
from weapon_fixtures import RAPIER


def duel(
    *features: type[Feature],
    level: int = 9,
    dexterity: int = 16,
    entries: list[Entry] | None = None,
) -> tuple[World, Creature, Creature]:
    ally = one("Ally", cell=Cell(2, 0), seat=ALLIES)
    hero = soulknife(level=level, dexterity=dexterity)
    features = (*features, HomingStrikes)
    return fight(*features, hero=hero, allies=[ally], entries=entries)


@pytest.mark.parametrize(
    ("d20", "die"),
    # 5 + 7 = 12 is 3 short, 2 + 7 = 9 is 6, and 7 + 7 = 14 is 1.
    [(5, 3), (2, 6), (7, 1), (7, 8)],
)
def test_a_miss_made_up_is_a_hit_and_expends_the_die(d20: int, die: int) -> None:
    world, hero, foe = duel()
    # The die is on the attack roll alone: 4 + 3 = 7.
    assert blade(world, hero, foe, [d20, die, 4]) == (Outcome.HIT, 7)
    assert dice(hero) == 7


@pytest.mark.parametrize(("d20", "die"), [(5, 2), (2, 5)])
def test_one_still_a_miss_expends_none(d20: int, die: int) -> None:
    world, hero, foe = duel()
    # 12 + 2 = 14, and 9 + 5 = 14.
    assert blade(world, hero, foe, [d20, die]).outcome is Outcome.MISS
    assert dice(hero) == 8


def test_a_hit_costs_nothing() -> None:
    world, hero, foe = duel()
    # 8 + 7 = 15; 4 + 3 = 7.
    assert blade(world, hero, foe, [8, 4]).damage_dealt == 7
    assert dice(hero) == 8


def test_a_natural_1_misses_whatever_is_added() -> None:
    world, hero, foe = duel()
    # 1 + 7 = 8 is 7 short, which a d8 could make up.
    assert blade(world, hero, foe, [1]).outcome is Outcome.CRITICAL_MISS
    assert dice(hero) == 8


def test_no_die_is_rolled_that_could_not_help() -> None:
    # Dexterity 10: 2 + 4 = 6 is 9 short, and 3 + 4 = 7 is 8 short.
    world, hero, foe = duel(dexterity=10)
    assert blade(world, hero, foe, [2]).outcome is Outcome.MISS
    world, hero, foe = duel(dexterity=10)
    assert blade(world, hero, foe, [3, 8, 4]).damage_dealt == 4


def test_a_d10_at_level_11() -> None:
    world, hero, foe = duel(level=11, dexterity=10)
    # 6 + 9 = 15; 1d6 with no modifier.
    assert blade(world, hero, foe, [2, 9, 4]).damage_dealt == 4
    assert dice(hero) == 7


class Guarded(HookSource):
    """5 more Armor Class against each attack."""

    __slots__ = ()

    ID = "test.guarded"

    @hook("on_incoming_attack_declared")
    def guard(self, ctx: AttackDeclaredContext) -> R:
        ctx.ac_bonus.add(flat=5)
        return R.APPLIED


def test_the_armour_class_is_the_one_it_missed() -> None:
    world, hero, foe = duel()
    foe.attach(Guarded(foe))
    # 5 + 7 = 12 is 8 short of 20.
    assert blade(world, hero, foe, [5, 8, 4]).damage_dealt == 7
    world, hero, foe = duel()
    foe.attach(Guarded(foe))
    # 4 + 7 = 11 is 9 short.
    assert blade(world, hero, foe, [4]).outcome is Outcome.MISS


def test_only_with_the_blade(strike: Strike) -> None:
    world, hero, foe = duel()
    # 5 + 7 = 12, with no die rolled.
    struck = strike(hero, foe, [5], weapon=RAPIER, world=world)
    assert struck.outcome is Outcome.MISS


def test_with_the_second_blade_and_what_a_hit_brings() -> None:
    world, hero, foe = duel(SneakAttack, Vex, PsychicBlades)
    # 1 + 7 misses.
    blade(world, hero, foe, [1])
    # 5 + 7 + 3 = 15: 2 + 3 = 5 of a d4, and 5d6 for 1 + 1 + 1 + 1 + 1 = 5.
    faces = [5, 3, 2, 1, 1, 1, 1, 1]
    assert take(world, hero, PsychicBlades, faces, target="first of enemies")
    # 10 of 60.
    assert foe.hp == 50
    assert dice(hero) == 7
    # Vexed: two d20s, the higher of 2 and 8 with 7 to hit, and 4 + 3 = 7.
    hero.economy.turn_started(hero.speed_ft)
    assert blade(world, hero, foe, [2, 8, 4]).damage_dealt == 7


def test_nothing_without_a_die_nor_when_the_policy_declines() -> None:
    world, hero, foe = duel()
    hero.resources.spend(ENERGY, 8)
    # 7 + 7 = 14, both times.
    assert blade(world, hero, foe, [7]).outcome is Outcome.MISS
    world, hero, foe = duel(entries=[])
    assert blade(world, hero, foe, [7]).outcome is Outcome.MISS
    assert dice(hero) == 8


def test_the_profile() -> None:
    world, hero, _ = duel()
    (homing,) = (f for f in hero.dispatcher.sources() if isinstance(f, HomingStrikes))
    assert HomingStrikes.BUFF_PROFILE is not None
    # A d8 at level 9.
    assert HomingStrikes.BUFF_PROFILE.of(homing) == Perturbation(to_hit=Amount("1d8"))
