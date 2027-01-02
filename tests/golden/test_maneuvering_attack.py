"""Maneuvering Attack (XPHB 95): "Add the Superiority Die roll to the attack's damage
roll, and choose a willing creature who can see or hear you. That creature can use its
Reaction to move up to half its Speed without provoking an Opportunity Attack from the
target of your attack."

The Battle Master is level 5: +6 with a longsword against AC 15, so a 9 hits, for
1d8 + 3; and four d8s. The ally is beside the foe, on its far side, with a Speed of 30
feet, so it moves 15, and goes to 20 feet from the foe.
"""

import pytest
from battle_master_fixtures import dice, fight, one
from mastery_fixtures import LATER

from dndsim.apl.apl import Entry
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.deafened import Deafened
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.features.classes.fighter.battle_master.maneuvering_attack import (
    ManeuveringAttack,
)
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost
from golden_harness import Strike
from interaction_fixtures import WEAPON


class Watch(HookSource):
    """Counts the offers of an Opportunity Attack its owner gets."""

    __slots__ = ("offers",)

    ID = "test.watch"

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner)
        self.offers = 0

    @hook("on_leave_reach")
    def offered(self, ctx: LeaveReachContext) -> R:
        self.offers += 1
        return R.SKIPPED


GO = Entry(
    ManeuveringAttack.ID, with_=(("go", "away_from nearest of enemies to 60 ft"),)
)


def three(entry: Entry = GO) -> tuple[Creature, Creature, Creature, Watch, Watch]:
    """The Battle Master, its ally, the foe, and what the foe and another see leave."""
    ally = one("Ally", cell=2, seat=LATER)
    foe, other = one("Foe"), one("Other", cell=2)
    other.position = Cell(2, 1)
    _, hero, _ = fight(
        ManeuveringAttack, allies=[ally], foes=[foe, other], entries=[entry]
    )
    watches = Watch(foe), Watch(other)
    foe.attach(watches[0])
    other.attach(watches[1])
    return hero, ally, foe, *watches


def ready(creature: Creature) -> bool:
    return creature.economy.can_spend(ActionCost.REACTION)


def test_the_ally_moves_and_the_target_has_no_opportunity_attack(
    strike: Strike,
) -> None:
    hero, ally, foe, targets, others = three()
    # 5 + 3 = 8, and 4.
    struck = strike(hero, foe, [9, 5, 4])
    assert struck.parts_by_source == {WEAPON: 8, ManeuveringAttack.ID: 4}
    assert dice(hero) == 3
    # From 5 feet, 15 more.
    assert ally.distance_to(foe) == 20
    assert (targets.offers, others.offers) == (0, 1)
    assert not ready(ally)
    assert ready(hero)


def test_on_hold_only_the_die_is_added(strike: Strike) -> None:
    hero, ally, foe, *_ = three(Entry(ManeuveringAttack.ID))
    # 5 + 3 + 4 = 12.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    assert ally.position == Cell(2, 0)
    assert ready(ally)


def test_an_ally_without_a_reaction_stays(strike: Strike) -> None:
    hero, ally, foe, *_ = three()
    ally.economy.spend(ActionCost.REACTION)
    # 5 + 3 + 4 = 12 all the same.
    assert strike(hero, foe, [9, 5, 4]).damage_dealt == 12
    assert ally.position == Cell(2, 0)


@pytest.mark.parametrize(
    ("blind", "deaf", "moves"),
    [(True, False, True), (False, True, True), (True, True, False)],
)
def test_an_ally_must_see_or_hear(
    strike: Strike, blind: bool, deaf: bool, moves: bool
) -> None:
    hero, ally, foe, *_ = three()
    if blind:
        ally.effects.apply(Blinded(ally))
    if deaf:
        ally.effects.apply(Deafened(ally))
    # The walk away starts in cell 2, where whoever neither sees nor hears stays.
    strike(hero, foe, [9, 5, 4])
    assert (ally.position != Cell(2, 0)) is moves


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    hero, _, foe, *_ = three()
    # 5 + 6 + 3 = 14, and 4 + 2 = 6.
    struck = strike(hero, foe, [20, 5, 6, 4, 2])
    assert struck.parts_by_source == {WEAPON: 14, ManeuveringAttack.ID: 6}


def test_not_when_the_policy_declines(strike: Strike) -> None:
    ally = one("Ally", cell=2, seat=LATER)
    _, hero, foe = fight(ManeuveringAttack, allies=[ally], entries=[])
    # 5 + 3 = 8.
    assert strike(hero, foe, [9, 5]).damage_dealt == 8
    assert ally.position == Cell(2, 0)
    assert dice(hero) == 4
