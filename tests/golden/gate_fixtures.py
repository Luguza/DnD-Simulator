"""Several features and one policy for a golden's hero, and what watches it."""

from collections.abc import Callable, Sequence
from typing import Any

from mastery_fixtures import HERO

from dndsim.actions.base import Action
from dndsim.apl.apl import Apl, Entry
from dndsim.core.rng import ScriptedRng
from dndsim.creatures.creature import Creature
from dndsim.engine.turn import offers, take_turn
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.hooks.contexts import (
    CheckResolvedContext,
    LeaveReachContext,
    SaveResolvedContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.source import HookSource
from interaction_fixtures import TABLES, creature

__all__ = ["Doomed", "Watch", "arm", "hero_of", "takes", "turn"]


def hero_of(level: int, **scores: Any) -> Creature:
    """A player character of `level` at the hero's place in the order, with 10 in
    each score not named."""
    hero = creature("Hero", level=level, player_character=True, **scores)
    hero.initiative = HERO
    return hero


def arm(
    hero: Creature, world: World, entries: Sequence[Entry], *features: type[Feature]
) -> Apl:
    """Attach `features` in order, and bind `entries` as the gate; return it."""
    for feature in features:
        hero.attach(feature(hero, tables=TABLES))
    ids = frozenset[str]().union(*(f.provides() for f in features))
    params = {
        name: tuple(
            p for f in features if name in {*f.provides(), *f.RIDES} for p in f.PARAMS
        )
        for name in ids
    }
    policy = Apl(entries, actions=ids, params=params).bind(hero, world)
    hero.dispatcher.bind(gate=policy)
    return policy


def takes(world: World, hero: Creature, policy: Apl, *faces: int) -> str | None:
    """Carry out the Command `policy` chooses now, rolling every one of `faces`,
    and return its id."""
    command = policy.choose(hero, offers(world, hero))
    if command is None:
        return None
    rng = ScriptedRng(faces)
    command.execute(rng=rng)
    assert rng.exhausted
    return command.ID


class _During:
    def __init__(self, act: Callable[[], None]) -> None:
        self.act = act

    def choose(self, actor: Creature, offers: Sequence[Action[Any]]) -> None:
        self.act()


def turn(
    world: World, one: Creature, round_number: int, act: Callable[[], None]
) -> None:
    """`one`'s turn, in which `act` happens and no Command is taken."""
    take_turn(world, one, round_number, policy=_During(act), rng=ScriptedRng([]))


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


class Doomed(HookSource):
    """Fails every check and saving throw by declaration."""

    __slots__ = ()

    ID = "test.doomed"

    @hook("on_check_resolved")
    def check(self, ctx: CheckResolvedContext) -> R:
        ctx.fail(self.ID)
        return R.APPLIED

    @hook("on_save_resolved")
    def save(self, ctx: SaveResolvedContext) -> R:
        ctx.fail(self.ID)
        return R.APPLIED
