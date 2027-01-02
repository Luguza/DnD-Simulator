"""Sentinel (XPHB 207): "Guardian. Immediately after a creature within 5 feet of you
takes the Disengage action or hits a target other than you with an attack, you can make
an Opportunity Attack against that creature. Halt. When you hit a creature with an
Opportunity Attack, the creature's Speed becomes 0 for the rest of the current turn."

Everybody has Strength 16 and level 5: a longsword at +6 for 1d8 + 3 against AC 15, so
an 8 misses and a 9 hits. What the Opportunity Attack rolls is the script given to
`fight`.
"""

from mastery_fixtures import FOES, HERO, LATER, at, fighter, seated

from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage
from dndsim.actions.move import Move
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.conditions.blinded import Blinded
from dndsim.core.rng import ScriptedRng
from dndsim.core.timeline import Duration, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.feats.sentinel import Sentinel
from dndsim.features.perturbation import Perturbation
from dndsim.rules.enums import ActionCost
from golden_harness import Strike
from interaction_fixtures import Policy
from weapon_fixtures import HALBERD, LONGSWORD


def fight(
    *rolls: int, cell: int = 1, allows: bool = True, reach: bool = False
) -> tuple[World, Creature, Creature, Creature]:
    """The hero at 0, with a halberd if it has `reach`, the foe at `cell` on its turn,
    and an ally beyond it."""
    weapon = HALBERD if reach else LONGSWORD
    hero = fighter("Hero", weapon, seat=HERO, strength=16)
    ally = fighter("Ally", LONGSWORD, seat=LATER, strength=16, cell=cell + 1)
    foe = fighter("Foe", LONGSWORD, strength=16, cell=cell)
    rng = ScriptedRng(rolls)
    world = seated([hero, ally], [foe], rng)
    hero.dispatcher.bind(gate=Policy(allows=allows))
    hero.attach(Sentinel(hero))
    hero.attach(OpportunityAttacks(hero, world=world, rng=rng))
    at(world, 1, FOES)
    foe.economy.turn_started(foe.speed_ft)
    return world, hero, ally, foe


def reacted(hero: Creature) -> bool:
    return not hero.economy.can_spend(ActionCost.REACTION)


def test_a_hit_on_another_is_answered_and_halts(strike: Strike) -> None:
    world, hero, ally, foe = fight(9, 4)
    # 5 + 3 = 8 off the ally, and 4 + 3 = 7 off the foe.
    strike(foe, ally, [9, 5])
    assert (ally.hp, foe.hp) == (52, 53)
    assert reacted(hero)
    assert (foe.speed_ft, foe.economy.movement_ft) == (0, 0)
    at(world, 1, FOES, TurnPhase.END)
    # Its own Speed again, 30 feet.
    assert foe.speed_ft == 30


def test_a_critical_hit_doubles_the_die(strike: Strike) -> None:
    _, _, ally, foe = fight(20, 4, 6)
    strike(foe, ally, [9, 5])
    # 4 + 6 + 3 = 13: 60 - 13 = 47.
    assert foe.hp == 47


def test_one_reaction_is_one_attack_and_a_miss_halts_nobody(strike: Strike) -> None:
    _, hero, ally, foe = fight(8)
    strike(foe, ally, [9, 5])
    strike(foe, ally, [9, 5])
    # 8 + 6 = 14 misses, and the second hit finds the Reaction spent; 30 feet.
    assert (foe.hp, foe.speed_ft, reacted(hero)) == (60, 30, True)


def test_a_miss_or_a_hit_on_the_hero_is_not_answered(strike: Strike) -> None:
    _, hero, ally, foe = fight()
    strike(foe, ally, [8])
    strike(foe, hero, [9, 5])
    assert not reacted(hero)


def test_nor_is_an_ally_s_hit(strike: Strike) -> None:
    world, hero, _, _ = fight()
    other = fighter("Other", cell=-1)
    near = fighter("Near", LONGSWORD, strength=16, seat=LATER, cell=-2)
    world.seat(other, "foes")
    world.seat(near, "heroes")
    strike(near, other, [9, 5])
    assert not reacted(hero)


def test_within_5_feet_whatever_the_reach(strike: Strike) -> None:
    _, hero, ally, foe = fight(cell=2, reach=True)
    strike(foe, ally, [9, 5])
    assert not reacted(hero)


def test_not_unseen_nor_when_declined(strike: Strike) -> None:
    _, hero, ally, foe = fight()
    hero.effects.apply(Blinded(hero))
    strike(foe, ally, [9, 5])
    assert not reacted(hero)
    _, hero, ally, foe = fight(allows=False)
    strike(foe, ally, [9, 5])
    assert not reacted(hero)


def test_a_disengage_is_answered_and_a_dash_is_not() -> None:
    _, hero, _, foe = fight()
    Dash(foe).execute(rng=ScriptedRng([]))
    assert not reacted(hero)
    _, hero, _, foe = fight(9, 4)
    Disengage(foe).execute(rng=ScriptedRng([]))
    # 4 + 3 = 7.
    assert (foe.hp, foe.speed_ft) == (53, 0)
    assert reacted(hero)


def test_a_creature_that_leaves_is_stopped_where_it_stands() -> None:
    world, hero, _, foe = fight(9, 4)
    far = fighter("Far", seat=LATER, cell=-6)
    world.seat(far, "heroes")
    Move(foe, far, world=world).execute(rng=ScriptedRng([]))
    # Hit for 4 + 3 = 7 past the hero, on the last square within its 5 feet.
    assert (foe.hp, foe.speed_ft) == (53, 0)
    assert foe.position.x == -1
    assert hero.distance_to(foe) == 5


def test_an_attack_of_the_hero_s_own_halts_nobody(strike: Strike) -> None:
    world, hero, _, foe = fight()
    at(world, 2, HERO)
    strike(hero, foe, [9, 5])
    # Its own Speed, 30 feet.
    assert foe.speed_ft == 30


def test_the_profile_is_the_halt() -> None:
    _, hero, _, _ = fight()
    assert Sentinel.DEBUFF_PROFILE is not None
    assert Sentinel.DEBUFF_PROFILE.of(Sentinel(hero)) == Perturbation(
        # Speed "becomes 0".
        speed=0,
        targets="target",
        duration=Duration.until_end_of_current_turn(),
    )
