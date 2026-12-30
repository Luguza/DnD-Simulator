"""Brutal Strike (XPHB 53): "If you use Reckless Attack, you can forgo any Advantage
on one Strength-based attack roll of your choice on your turn. The chosen attack roll
mustn't have Disadvantage. If the chosen attack roll hits, the target takes an extra
1d10 damage of the same type [...], and you can cause one Brutal Strike effect of your
choice."

The hero is level 9 (proficiency +4) with Strength 16 (+3): a greatsword at +7 for
2d6 + 3 against AC 15, so a 7 misses and an 8 hits. It takes Reckless Attack whenever
it is offered unless told otherwise, and Brutal Strike whenever it can. Everybody has a
Speed of 30 feet.
"""

import pytest
from mastery_fixtures import FOES, HERO, LATER, at, fighter, seated

from dndsim.actions.dodge import Dodging
from dndsim.apl.apl import Apl, Entry
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.barbarian.brutal_strike import BrutalStrike
from dndsim.features.classes.barbarian.reckless_attack import RecklessAttack
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Outcome, Size
from golden_harness import Strike
from interaction_fixtures import WEAPON, Hindered, Resists, creature
from weapon_fixtures import GREATSWORD, RAPIER

BRUTAL = BrutalStrike.ID


class Watch(HookSource):
    """Counts the offers of an Opportunity Attack its owner gets."""

    ID = "test.watch"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.offers = 0

    @hook("on_leave_reach")
    def offered(self, ctx: LeaveReachContext) -> R:
        self.offers += 1
        return R.SKIPPED


def barbarian(
    name: str = "Hero", *, seat: InitiativeKey = HERO, cell: int = 0
) -> Creature:
    hero = creature(
        name, cell=cell, strength=16, dexterity=18, level=9, weapon=GREATSWORD
    )
    hero.initiative = seat
    return hero


def arm(hero: Creature, world: World, *, reckless: bool = True, **chosen: str) -> None:
    """Both features on `hero`, its policy's Brutal Strike as `chosen`."""
    rows = [Entry(BRUTAL, with_=tuple(chosen.items()))]
    if reckless:
        rows.append(Entry(RecklessAttack.ID))
    ids = [RecklessAttack.ID, BRUTAL]
    apl = Apl(rows, actions=ids, params={BRUTAL: BrutalStrike.PARAMS})
    hero.dispatcher.bind(gate=apl.bind(hero, world))
    # Reckless Attack second, which is an order a build may name them in.
    hero.attach(BrutalStrike(hero))
    hero.attach(RecklessAttack(hero))


def fight(
    *, reckless: bool = True, size: Size = Size.MEDIUM, **chosen: str
) -> tuple[World, Creature, Creature]:
    """The hero's turn in round 1, with a foe 5 feet away."""
    hero, foe = barbarian(), fighter("Foe", cell=1, size=size)
    world = seated([hero], [foe], ScriptedRng([]))
    arm(hero, world, reckless=reckless, **chosen)
    return world, hero, foe


# --- The damage ------------------------------------------------------------------


def test_the_advantage_is_forgone_for_1d10(strike: Strike) -> None:
    _, hero, foe = fight()
    # One d20, 8 + 7 = 15 hits; 4 + 5 + 3 = 12, and the d10's 6.
    struck = strike(hero, foe, [8, 4, 5, 6])
    assert struck.parts_by_source == {WEAPON: 12, BRUTAL: 6}
    assert struck.damage_dealt == 18


def test_a_critical_hit_doubles_the_d10(strike: Strike) -> None:
    _, hero, foe = fight()
    # 4d6 of 1s + 3 = 7, and 2d10: 6 + 7 = 13.
    struck = strike(hero, foe, [20, 1, 1, 1, 1, 6, 7])
    assert struck.outcome is Outcome.CRITICAL_HIT
    assert struck.parts_by_source == {WEAPON: 7, BRUTAL: 13}


def test_the_damage_is_the_weapon_s_type(strike: Strike) -> None:
    _, hero, foe = fight()
    foe.attach(Resists(foe, GREATSWORD.damage_type))
    # 12 + 6 = 18 Slashing, halved whole: 9.
    assert strike(hero, foe, [8, 4, 5, 6]).damage_dealt == 9


def test_one_attack_roll_a_turn(strike: Strike) -> None:
    world, hero, foe = fight()
    strike(hero, foe, [8, 1, 1, 6])
    # The next has Reckless Attack's Advantage, and 1 + 1 + 3 = 5 alone.
    assert strike(hero, foe, [2, 8, 1, 1]).parts_by_source == {WEAPON: 5}
    # Nor on the foe's turn.
    at(world, 1, FOES)
    assert strike(hero, foe, [2, 8, 1, 1]).parts_by_source == {WEAPON: 5}
    at(world, 2, HERO)
    assert strike(hero, foe, [8, 1, 1, 6]).parts_by_source == {WEAPON: 5, BRUTAL: 6}


def test_a_miss_is_the_one_chosen(strike: Strike) -> None:
    _, hero, foe = fight()
    # 7 + 7 = 14 misses. The next hits for 1 + 1 + 3 = 5 alone.
    assert strike(hero, foe, [7]).outcome is Outcome.MISS
    assert strike(hero, foe, [2, 8, 1, 1]).parts_by_source == {WEAPON: 5}
    assert foe.speed_ft == 30


# --- When it cannot be chosen ------------------------------------------------------


def test_not_without_reckless_attack(strike: Strike) -> None:
    _, hero, foe = fight(reckless=False)
    # 1 + 1 + 3 = 5 on one d20, and no d10.
    assert strike(hero, foe, [8, 1, 1]).parts_by_source == {WEAPON: 5}


def test_not_on_a_roll_that_has_disadvantage(strike: Strike) -> None:
    _, hero, foe = fight()
    hindered = Hindered(hero)
    hero.attach(hindered)
    # Advantage and Disadvantage cancel: one d20, 5 and no d10.
    assert strike(hero, foe, [8, 1, 1]).parts_by_source == {WEAPON: 5}
    # Another roll of the turn, without, is chosen instead.
    hero.detach(hindered)
    assert strike(hero, foe, [8, 1, 1, 6]).parts_by_source == {WEAPON: 5, BRUTAL: 6}


def test_not_on_a_dexterity_attack(strike: Strike) -> None:
    _, hero, foe = fight()
    # Dexterity 18: one d20, 5 + 4 = 9, and the choice is left for the greatsword.
    rapier = strike(hero, foe, [8, 5], weapon=RAPIER)
    assert rapier.parts_by_source == {WEAPON: 9}
    assert strike(hero, foe, [8, 1, 1, 6]).parts_by_source == {WEAPON: 5, BRUTAL: 6}


def test_disadvantage_the_target_imposes_spoils_the_strike(strike: Strike) -> None:
    _, hero, foe = fight()
    foe.effects.apply(Dodging(foe, duration=Duration.until_end_of_current_turn()))
    # Declared as approximated: the lower of 19 and 8 hits, for 5 and no d10, and
    # the foe keeps its 30 feet.
    assert strike(hero, foe, [19, 8, 1, 1]).parts_by_source == {WEAPON: 5}
    assert foe.speed_ft == 30


# --- Hamstring Blow ----------------------------------------------------------------


def test_hamstring_blow_takes_15_feet_until_the_next_turn(strike: Strike) -> None:
    world, hero, foe = fight(blow="hamstring")
    strike(hero, foe, [8, 1, 1, 6])
    # 30 - 15 = 15.
    assert foe.speed_ft == 15
    at(world, 1, FOES)
    assert foe.speed_ft == 15
    at(world, 2, HERO)
    assert foe.speed_ft == 30


def test_only_the_most_recent_hamstring_blow_holds(strike: Strike) -> None:
    hero, foe = barbarian(), fighter("Foe", cell=1)
    other = barbarian("Other", seat=LATER, cell=2)
    world = seated([hero, other], [foe])
    arm(hero, world)
    arm(other, world)
    strike(hero, foe, [8, 1, 1, 6])
    at(world, 1, LATER)
    strike(other, foe, [8, 1, 1, 6])
    # 30 - 15 = 15, once.
    assert foe.speed_ft == 15
    # The other's lasts past the hero's turn, to the other's own.
    at(world, 2, HERO)
    assert foe.speed_ft == 15
    # And the hero's, made then, past the other's.
    strike(hero, foe, [8, 1, 1, 6])
    at(world, 2, LATER)
    assert foe.speed_ft == 15
    at(world, 3, HERO)
    assert foe.speed_ft == 30


def test_no_effect_is_a_choice(strike: Strike) -> None:
    _, hero, foe = fight(blow="none")
    # The d10's 6 all the same.
    struck = strike(hero, foe, [8, 1, 1, 6])
    assert struck.parts_by_source == {WEAPON: 5, BRUTAL: 6}
    assert (foe.speed_ft, hero.distance_to(foe)) == (30, 5)


# --- Forceful Blow -----------------------------------------------------------------


@pytest.mark.parametrize("size", [Size.MEDIUM, Size.HUGE])
def test_forceful_blow_pushes_15_feet_whatever_the_size(
    strike: Strike, size: Size
) -> None:
    _, hero, foe = fight(size=size, blow="forceful", follow="0")
    struck = strike(hero, foe, [8, 1, 1, 6])
    assert struck.parts_by_source == {WEAPON: 5, BRUTAL: 6}
    # 5 + 15 = 20 feet away, at its whole Speed.
    assert hero.distance_to(foe) == 20
    assert foe.speed_ft == 30


def test_the_hero_can_follow_without_provoking(strike: Strike) -> None:
    world, hero, foe = fight(blow="forceful")
    beside = fighter("Beside", cell=-1)
    world.seat(beside, "foes")
    watch = Watch(beside)
    beside.attach(watch)
    strike(hero, foe, [8, 1, 1, 6])
    # Half of 30 feet: 20 - 15 = 5, out of the other's reach.
    assert hero.distance_to(foe) == 5
    assert hero.distance_to(beside) == 20
    assert watch.offers == 0


def test_a_miss_pushes_nobody(strike: Strike) -> None:
    _, hero, foe = fight(blow="forceful")
    # 7 + 7 = 14 misses; 5 feet away still.
    strike(hero, foe, [7])
    assert hero.distance_to(foe) == 5
