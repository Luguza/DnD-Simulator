"""Musician (XPHB 201): "As you finish a Short or Long Rest, you can play a song on a
Musical Instrument with which you have proficiency and give Heroic Inspiration to allies
who hear the song. The number of allies you can affect in this way equals your
Proficiency Bonus."

The Musician's Proficiency Bonus is 3 at level 5 and 2 at level 1. It starts a fight as
after a Long Rest. An ally has Strength 16 and a longsword at +6 for 1d8 + 3 against AC
15, so an 8 misses and a 9 hits.
"""

import pytest
from mastery_fixtures import seated

from dndsim.apl.apl import Apl, Entry
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import apply_pending
from dndsim.engine.world import World
from dndsim.features.feats.musician import Musician
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.hooks.contexts import EncounterContext, RestContext
from dndsim.hooks.definitions import ON_ENCOUNTER_START, ON_LONG_REST, ON_SHORT_REST
from dndsim.hooks.registry import HookSpec
from dndsim.rules.enums import Outcome
from golden_harness import Strike
from interaction_fixtures import creature, dummy
from weapon_fixtures import LONGSWORD


def party(
    allies: int, *, level: int = 5
) -> tuple[World, Creature, list[Creature], Creature]:
    """The Musician, its `allies` and a foe, before the fight."""
    hero = creature("Hero", level=level)
    others = [
        creature(f"Ally {n}", cell=2, strength=16, weapon=LONGSWORD)
        for n in range(allies)
    ]
    foe = dummy()
    hero.attach(Musician(hero))
    return seated([hero, *others], [foe]), hero, others, foe


def begin(world: World) -> None:
    """A fight begins."""
    ctx = EncounterContext(combatants=tuple(world))
    for one in world:
        one.dispatch(ON_ENCOUNTER_START, ctx)
    apply_pending(ctx, *world)
    ctx.close()


def rest(one: Creature, spec: HookSpec) -> None:
    ctx = RestContext(creature=one, is_long_rest=spec is ON_LONG_REST)
    one.dispatch(spec, ctx)
    ctx.close()


def inspired(one: Creature) -> int:
    return sum(isinstance(effect, HeroicInspiration) for effect in one.effects)


@pytest.mark.parametrize(
    ("level", "given"),
    [
        # A Proficiency Bonus of 3, and of 2.
        (5, [1, 1, 1, 0]),
        (1, [1, 1, 0, 0]),
    ],
)
def test_as_many_allies_as_the_proficiency_bonus(level: int, given: list[int]) -> None:
    world, hero, allies, foe = party(4, level=level)
    begin(world)
    assert [inspired(ally) for ally in allies] == given
    assert (inspired(hero), inspired(foe)) == (0, 0)


def test_one_who_has_it_is_passed_over() -> None:
    world, _, allies, _ = party(4)
    allies[1].effects.apply(HeroicInspiration(allies[1]))
    begin(world)
    # Three given, and the one that was there: each of the 4 has one.
    assert [inspired(ally) for ally in allies] == [1, 1, 1, 1]


def test_two_musicians_inspire_six() -> None:
    world, hero, allies, _ = party(6)
    allies[0].attach(Musician(allies[0]))
    begin(world)
    # The hero's go to allies 0, 1 and 2, and ally 0's to the hero, 3 and 4.
    assert inspired(hero) == 1
    assert [inspired(ally) for ally in allies] == [1, 1, 1, 1, 1, 0]


def test_a_song_is_for_one_fight_until_the_next_rest() -> None:
    world, hero, (ally,), _ = party(1)
    for spec in (ON_SHORT_REST, ON_LONG_REST):
        begin(world)
        assert inspired(ally) == 1
        ally.effects.remove(next(iter(ally.effects)))
        begin(world)
        assert inspired(ally) == 0
        rest(hero, spec)
    begin(world)
    assert inspired(ally) == 1


def test_an_ally_whose_policy_may_expends_it(strike: Strike) -> None:
    world, _, (ally,), foe = party(1)
    gates = HeroicInspiration.gates()
    policy = Apl([Entry("heroic_inspiration.attack")], actions=gates)
    ally.dispatcher.bind(gate=policy.bind(ally, world))
    begin(world)
    # The 8 is rolled again as a 9, which hits for 4 + 3; the next 8 stands.
    assert strike(ally, foe, [8, 9, 4]).damage_dealt == 7
    assert strike(ally, foe, [8]).outcome is Outcome.MISS
