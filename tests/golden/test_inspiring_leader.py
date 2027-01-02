"""Inspiring Leader (XPHB 204): "Bolstering Performance. When you finish a Short or Long
Rest, you can give an inspiring performance: a speech, song, or dance. When you do so,
choose up to six allies (which can include yourself) within 30 feet of yourself who
witness the performance. The chosen creatures each gain Temporary Hit Points equal to
your character level plus the modifier of the ability you increased with this feat."

A fight starts as after a Long Rest. The leader has increased its Wisdom, 16 for +3, or
its Charisma, 14 for +2.
"""

from collections.abc import Sequence
from types import MappingProxyType
from typing import Any

import pytest
from mastery_fixtures import FOES, HERO, fighter, seated

from dndsim.actions.base import Action
from dndsim.core.geometry import Cell
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import apply_pending
from dndsim.creatures.stats import StatBlock
from dndsim.engine.encounter import Encounter
from dndsim.engine.world import World
from dndsim.features.feats.inspiring_leader import InspiringLeader
from dndsim.hooks.contexts import EncounterContext, RestContext
from dndsim.hooks.definitions import ON_ENCOUNTER_START, ON_LONG_REST, ON_SHORT_REST
from dndsim.hooks.registry import HookSpec
from dndsim.rules.enums import Ability


class Idle:
    """Does nothing on any turn."""

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        return None


def leader(raised: Ability = Ability.WISDOM, level: int = 5) -> Creature:
    scores = {Ability.WISDOM: 16, Ability.CHARISMA: 14}
    hero = Creature(
        name="Leader",
        stats=StatBlock(
            abilities=MappingProxyType({**dict.fromkeys(Ability, 10), **scores}),
            max_hp=60,
            level=level,
        ),
        position=Cell(0, 0),
        initiative=HERO,
    )
    hero.attach(InspiringLeader(hero, raised=raised))
    return hero


def start(world: World, hero: Creature) -> None:
    """A fight starts."""
    ctx = EncounterContext(combatants=tuple(world))
    hero.dispatch(ON_ENCOUNTER_START, ctx)
    apply_pending(ctx, hero)
    ctx.close()


def rest(hero: Creature, spec: HookSpec) -> None:
    ctx = RestContext(creature=hero, is_long_rest=spec is ON_LONG_REST)
    hero.dispatch(spec, ctx)
    apply_pending(ctx, hero)
    ctx.close()


@pytest.mark.parametrize(
    ("raised", "level", "amount"),
    [
        (Ability.WISDOM, 5, 8),  # 5 + 3
        (Ability.CHARISMA, 5, 7),  # 5 + 2
        (Ability.WISDOM, 9, 12),  # 9 + 3
    ],
)
def test_level_and_modifier_for_the_leader_and_its_allies(
    raised: Ability, level: int, amount: int
) -> None:
    hero = leader(raised, level)
    # 50 feet away: the rest is where they stood together.
    ally, foe = fighter("Ally", cell=10), fighter("Foe", cell=1)
    world = seated([hero, ally], [foe], ScriptedRng([]))
    start(world, hero)
    assert (hero.temp_hp, ally.temp_hp, foe.temp_hp) == (amount, amount, 0)


def test_as_an_encounter_begins() -> None:
    hero, foe = leader(), fighter("Foe", cell=1)
    world = World()
    # A d20 and a tiebreak each.
    rng = ScriptedRng([10, 1, 9, 1])
    encounter = Encounter(world, policy=Idle(), rng=rng, max_rounds=1)
    encounter.join(hero, "heroes")
    encounter.join(foe, "foes")
    encounter.run()
    # 5 + 3.
    assert (hero.temp_hp, foe.temp_hp) == (8, 0)


def test_six_creatures_the_leader_among_them() -> None:
    hero = leader()
    allies = [fighter(f"Ally {n}", cell=n, seat=FOES) for n in range(1, 7)]
    start(seated([hero, *allies], [], ScriptedRng([])), hero)
    # 5 + 3, and the sixth ally is one too many.
    assert [one.temp_hp for one in (hero, *allies)] == [8, 8, 8, 8, 8, 8, 0]


def test_an_ally_at_0_hit_points_witnessed_nothing() -> None:
    hero, ally = leader(), fighter("Ally", cell=1)
    world = seated([hero, ally], [], ScriptedRng([]))
    ally.hp = 0
    start(world, hero)
    # 5 + 3.
    assert (hero.temp_hp, ally.temp_hp) == (8, 0)


def test_more_than_that_is_kept() -> None:
    hero, ally = leader(), fighter("Ally", cell=1)
    world = seated([hero, ally], [], ScriptedRng([]))
    hero.temp_hp, ally.temp_hp = 10, 3
    start(world, hero)
    # The better of 10 and 8, and of 3 and 8.
    assert (hero.temp_hp, ally.temp_hp) == (10, 8)


@pytest.mark.parametrize("spec", [ON_SHORT_REST, ON_LONG_REST])
def test_once_for_each_rest(spec: HookSpec) -> None:
    hero = leader()
    world = seated([hero], [], ScriptedRng([]))
    start(world, hero)
    hero.temp_hp = 0
    start(world, hero)
    assert hero.temp_hp == 0
    rest(hero, spec)
    # The performance counts from the next fight on, for 5 + 3, and once.
    assert hero.temp_hp == 0
    start(world, hero)
    assert hero.temp_hp == 8
    hero.temp_hp = 0
    start(world, hero)
    assert hero.temp_hp == 0


def test_a_rest_before_the_first_fight_gives_no_second() -> None:
    hero = leader()
    world = seated([hero], [], ScriptedRng([]))
    rest(hero, ON_SHORT_REST)
    start(world, hero)
    hero.temp_hp = 0
    start(world, hero)
    assert hero.temp_hp == 0
