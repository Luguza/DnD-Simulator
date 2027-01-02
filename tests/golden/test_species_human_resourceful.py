"""Resourceful (XPHB 194): "You gain Heroic Inspiration whenever you finish a Long
Rest." Expended, it is a die rolled again (XPHB 368): "you can expend it to reroll any
die immediately after rolling it, and you must use the new roll."

The Human has Strength 16 and a longsword, for 1d8 + 3 against AC 15: at level 5 an 8
misses and a 9 hits, and at level 10 a 7 misses and an 8 hits. It starts a fight as
after a Long Rest.
"""

from gate_fixtures import arm, hero_of, turn
from mastery_fixtures import seated

from dndsim.apl.apl import Entry
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import apply_pending
from dndsim.engine.turn import roll_initiative
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.champion.heroic_warrior import HeroicWarrior
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.features.species.human.resourceful import Resourceful
from dndsim.hooks.contexts import RestContext
from dndsim.hooks.definitions import ON_LONG_REST
from dndsim.rules.enums import Outcome
from golden_harness import ScriptedRngFactory, Strike
from interaction_fixtures import dummy
from weapon_fixtures import LONGSWORD


def fight(
    *features: type[Feature], level: int = 5, spends: str = "attack"
) -> tuple[World, Creature, Creature]:
    hero, foe = hero_of(level, strength=16, weapon=LONGSWORD), dummy()
    world = seated([hero], [foe])
    entry = Entry(f"heroic_inspiration.{spends}")
    arm(hero, world, [entry], Resourceful, *features)
    return world, hero, foe


def inspired(hero: Creature) -> int:
    return sum(isinstance(effect, HeroicInspiration) for effect in hero.effects)


def long_rest(hero: Creature) -> None:
    ctx = RestContext(creature=hero, is_long_rest=True)
    hero.dispatch(ON_LONG_REST, ctx)
    apply_pending(ctx, hero)
    ctx.close()


def test_one_reroll_from_the_start_and_after_each_long_rest(strike: Strike) -> None:
    _, hero, foe = fight()
    # The 8 is rolled again as a 9, which hits for 4 + 3; the next 8 stands.
    assert strike(hero, foe, [8, 9, 4]).damage_dealt == 7
    assert strike(hero, foe, [8]).outcome is Outcome.MISS
    long_rest(hero)
    assert strike(hero, foe, [8, 9, 4]).damage_dealt == 7


def test_one_kept_over_a_long_rest_is_not_two() -> None:
    _, hero, _ = fight()
    long_rest(hero)
    assert inspired(hero) == 1


def test_initiative_can_spend_it(scripted_rng: ScriptedRngFactory) -> None:
    _, hero, _ = fight(spends="initiative")
    # 4, rolled again as 17, for a Dexterity modifier of 0; the last is the tiebreak's.
    assert roll_initiative(hero, rng=scripted_rng([4, 17, 5])).initiative == 17
    assert inspired(hero) == 0


def test_beside_heroic_warrior(strike: Strike) -> None:
    world, hero, foe = fight(HeroicWarrior, level=10)

    def attack() -> None:
        # One, not two: 7 + 7 = 14 misses and is rolled again as an 8, for 4 + 3; the
        # next 7 stands.
        assert inspired(hero) == 1
        assert strike(hero, foe, [7, 8, 4]).damage_dealt == 7
        assert strike(hero, foe, [7]).outcome is Outcome.MISS

    turn(world, hero, 1, attack)
    turn(world, hero, 2, attack)
