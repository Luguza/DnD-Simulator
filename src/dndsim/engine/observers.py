"""Telling everyone else about an event: the `on_observed_*` hooks, a creature
coming within a radius, and an action being taken.

An event is offered to each living creature above 0 hit points that listens, in
initiative order, after the creatures it is about have answered. Whom each hook
leaves out is `docs/decisions.md` § w3w.
"""

from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

from dndsim.core.errors import FeatureContractError
from dndsim.core.geometry import Cell, in_reach
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import apply_pending, one_event
from dndsim.hooks.contexts import ActionContext, Context, EnterRadiusContext
from dndsim.hooks.definitions import (
    ON_ACTION,
    ON_ACTION_TAKEN,
    ON_ENTER_RADIUS,
    ON_OBSERVED_ACTION,
)
from dndsim.hooks.registry import HookSpec
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = [
    "Audience",
    "action_refused",
    "action_taken",
    "entered",
    "observe",
    "observed",
]


class Audience(Protocol):
    """An encounter, as an event looks for who observes it."""

    @property
    def observed(self) -> Mapping[HookSpec, int]:
        """How many seated creatures listen to each observed hook, by hook;
        one nobody listens to is absent."""
        ...

    def observers(self, spec: HookSpec) -> list[Creature]:
        """The seated creatures that could answer `spec` now, in initiative
        order."""
        ...


def observed(creature: Creature, spec: HookSpec) -> bool:
    """Whether anybody in `creature`'s encounter listens to `spec`."""
    audience = creature.effects.follow_ups
    return audience is not None and spec in audience.observed


def observe(
    spec: HookSpec,
    ctx: Context,
    *about: Creature,
    still: Callable[[], bool] | None = None,
) -> None:
    """Dispatch `spec` over `ctx` to every observer but the creatures the event
    is `about`, whose own hooks have been dispatched. With `still`, no further
    one is told once it answers no. The caller drains and closes `ctx`."""
    audience = about[0].effects.follow_ups
    if audience is None or spec not in audience.observed:
        return
    for creature in audience.observers(spec):
        if still is not None and not still():
            return
        # Asked again: an earlier observer may have dropped or stopped it.
        if creature in about or creature.is_down:
            continue
        creature.dispatch(spec, ctx)


def entered(mover: Creature, origin: Cell, moved: Sequence[Creature] = ()) -> None:
    """Offer `on_enter_radius` to each source whose radius `mover` was outside
    of at `origin` and that its step brought it into, unless an earlier one
    has moved it out again. `moved` are the
    creatures that took the same step, whom it came no nearer to. A mover at 0
    hit points enters nothing."""
    audience = mover.effects.follow_ups
    if audience is None or ON_ENTER_RADIUS not in audience.observed:
        return
    # Settled before anybody answers: one that moves the mover leaves the others
    # to be told of a step that brought it to them all.
    told = [
        (creature, inside)
        for creature in audience.observers(ON_ENTER_RADIUS)
        if creature is not mover
        and creature not in moved
        and (inside := _entered_by(creature, mover, origin))
    ]
    for creature, inside in told:
        if mover.is_down:
            return
        if creature.is_down:
            continue
        still = {
            source
            for source in inside
            if _within(creature, mover, mover.position, source.radius_ft)
        }
        if not still:
            continue
        ctx = EnterRadiusContext(creature=creature, mover=mover, origin=origin)
        # One event: what an attack made here starts finds the Reaction spent.
        with one_event(creature):
            creature.dispatcher.dispatch(ON_ENTER_RADIUS, ctx, only=still)
            _settle(ctx, ON_ENTER_RADIUS, creature, mover)


def _entered_by(watcher: Creature, mover: Creature, origin: Cell) -> set[HookSource]:
    """The sources on `watcher` whose radius `mover`'s step from `origin`
    brought it into."""
    sources = {bound.source for bound in watcher.dispatcher.handlers(ON_ENTER_RADIUS)}
    return {
        source
        for source in sources
        if _within(watcher, mover, mover.position, source.radius_ft)
        and not _within(watcher, mover, origin, source.radius_ft)
    }


def _within(watcher: Creature, mover: Creature, square: Cell, radius_ft: int) -> bool:
    """Whether `mover`, were it on `square`, is within `radius_ft`."""
    return in_reach(
        watcher.position,
        square,
        radius_ft,
        origin_size=watcher.size,
        destination_size=mover.size,
    )


def action_refused(
    creature: Creature, action: str, kind: ActionKind | None, cost: ActionCost | None
) -> bool:
    """Dispatch `on_action`, and return whether a handler refused it."""
    if not creature.dispatcher.handlers(ON_ACTION):
        return False
    ctx = ActionContext(creature=creature, action=action, kind=kind, cost=cost)
    creature.dispatch(ON_ACTION, ctx)
    apply_pending(ctx, creature)
    ctx.close()
    return ctx.vetoed


def action_taken(
    creature: Creature, action: str, kind: ActionKind | None, cost: ActionCost | None
) -> None:
    """Dispatch `on_action_taken` to `creature` and `on_observed_action` to
    everyone else."""
    if not creature.dispatcher.handlers(ON_ACTION_TAKEN) and not observed(
        creature, ON_OBSERVED_ACTION
    ):
        return
    ctx = ActionContext(creature=creature, action=action, kind=kind, cost=cost)
    creature.dispatch(ON_ACTION_TAKEN, ctx)
    observe(ON_OBSERVED_ACTION, ctx, creature)
    _settle(ctx, ON_ACTION_TAKEN, creature)


def _settle(ctx: Context, spec: HookSpec, *among: Creature) -> None:
    apply_pending(ctx, *among)
    ctx.close()
    if ctx.vetoed:
        raise FeatureContractError(
            f"{ctx.veto_reason} vetoed at {spec.name}, which cannot be called "
            "off: it has already happened. A feature that refuses an action "
            "does so at on_action."
        )
