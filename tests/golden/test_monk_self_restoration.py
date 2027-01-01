"""Self-Restoration (XPHB 103): "Through sheer force of will, you can remove one of the
following conditions from yourself at the end of each of your turns: Charmed,
Frightened, or Poisoned."

Hunger has no place in a fight (`SelfRestoration.NEEDS_HOOK`).
"""

from gate_fixtures import turn

from dndsim.apl.apl import Entry
from dndsim.conditions.blinded import Blinded
from dndsim.conditions.charmed import Charmed
from dndsim.conditions.frightened import Frightened
from dndsim.conditions.poisoned import Poisoned
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.classes.monk.self_restoration import SelfRestoration
from dndsim.rules.enums import Condition
from monk_fixtures import fight, monk

FRIGHTENED, POISONED = Condition.FRIGHTENED, Condition.POISONED


def pass_turn(world: World, one: Creature, number: int) -> None:
    turn(world, one, number, lambda: None)


def afflicted(
    entries: list[Entry] | None = None,
) -> tuple[World, Creature, Creature]:
    """The Monk, Poisoned and Frightened of the foe."""
    world, hero, foe = fight(SelfRestoration, hero=monk(level=10), entries=entries)
    hero.effects.apply(Poisoned(hero))
    hero.effects.apply(Frightened(hero, caster=foe))
    return world, hero, foe


def test_one_at_the_end_of_each_of_its_turns() -> None:
    world, hero, foe = afflicted()
    seen: list[frozenset[Condition]] = []
    turn(world, hero, 1, lambda: seen.append(hero.conditions))
    # Both for all of the turn.
    assert seen == [{FRIGHTENED, POISONED}]
    assert hero.conditions == {POISONED}
    pass_turn(world, foe, 1)
    assert hero.conditions == {POISONED}
    pass_turn(world, hero, 2)
    assert not hero.conditions


def test_the_one_the_policy_names_first() -> None:
    world, hero, _ = afflicted(
        [Entry(SelfRestoration.ID, with_=(("first", "poisoned"),))]
    )
    pass_turn(world, hero, 1)
    assert hero.conditions == {FRIGHTENED}


def test_charmed_too_and_by_everybody() -> None:
    world, hero, foe = fight(SelfRestoration, hero=monk(level=10))
    for charmer in (foe, hero):
        hero.effects.apply(Charmed(hero, caster=charmer))
    pass_turn(world, hero, 1)
    # One condition, whoever gave it.
    assert not hero.conditions


def test_no_other_condition() -> None:
    world, hero, _ = fight(SelfRestoration, hero=monk(level=10))
    hero.effects.apply(Blinded(hero))
    pass_turn(world, hero, 1)
    assert hero.conditions == {Condition.BLINDED}


def test_not_when_the_policy_declines() -> None:
    world, hero, _ = afflicted([])
    pass_turn(world, hero, 1)
    assert hero.conditions == {FRIGHTENED, POISONED}
