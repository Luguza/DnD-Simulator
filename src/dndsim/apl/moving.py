"""The walk a `move:` clause asks for: one on the turn's movement, or, as the
`PolicyHeading` a `with:` parameter that `moves` comes to, one a feature grants
(`docs/decisions.md` § w2e, § w4k)."""

from typing import Any

from dndsim.actions.move import Heading, Move, Retreat, Walk
from dndsim.apl.expr import MoveClause, MoveMode
from dndsim.apl.namespace import Namespace, TriggerProxy
from dndsim.apl.schema import Kind
from dndsim.core.geometry import in_reach
from dndsim.creatures.creature import Creature
from dndsim.engine.triggers import Allowance

__all__ = ["PolicyHeading", "candidates", "walk_of"]


class PolicyHeading(Heading):
    """A `move:` clause of one policy, answered when the walk begins, over
    `target` and `trigger` as they were when the policy was asked.

    Its selector reads from the policy's own creature, whoever walks.
    """

    __slots__ = ("_clause", "_namespace", "_target", "_trigger")

    def __init__(self, clause: MoveClause, namespace: Namespace) -> None:
        self._clause = clause
        self._namespace = namespace
        self._target = namespace.target.creature
        self._trigger = _copy(namespace.trigger)

    @property
    def source(self) -> str:
        return self._clause.source

    def walk(self, mover: Creature, allowance: Allowance) -> Walk | None:
        namespace = self._namespace
        target, trigger = namespace.target.creature, _copy(namespace.trigger)
        namespace.target.bind(self._target)
        namespace.trigger.take(self._trigger)
        try:
            return walk_of(self._clause, namespace, mover, allowance)
        finally:
            namespace.target.bind(target)
            namespace.trigger.take(trigger)

    def __repr__(self) -> str:
        return f"<PolicyHeading {self.source}>"


def _copy(trigger: TriggerProxy) -> TriggerProxy:
    copied = TriggerProxy()
    copied.take(trigger)
    return copied


def candidates(chosen: Any, kind: Kind) -> tuple[Creature, ...]:
    """What a selector of `kind` picked, in order."""
    if kind is Kind.GROUP:
        return tuple(chosen)
    return () if chosen is None else (chosen,)


def walk_of(
    clause: MoveClause,
    namespace: Namespace,
    actor: Creature,
    allowance: Allowance | None = None,
) -> Walk | None:
    """The first legal walk the clause's selector gives `actor`, on its turn's
    movement or on `allowance`; or `None`."""
    selector = clause.selector
    if clause.mode is MoveMode.HOLD or selector is None:
        return None
    world = namespace.world
    for creature in candidates(selector.fn(namespace), selector.kind):
        walk: Walk
        if clause.mode is MoveMode.TOWARD:
            if in_reach(
                actor.position,
                creature.position,
                actor.reach_ft,
                origin_size=actor.size,
                destination_size=creature.size,
            ):
                # Arrived: walking on toward a later pick would leave this one.
                return None
            walk = Move(actor, creature, world=world, allowance=allowance)
        else:
            walk = Retreat(
                actor,
                creature,
                world=world,
                keep_ft=_keep(clause, actor),
                allowance=allowance,
            )
        if walk.is_legal():
            return walk
    return None


def _keep(clause: MoveClause, actor: Creature) -> int | None:
    """`to <n> ft`, or with `to_max_range` the normal range of what the actor
    wields; `None`, as far as it can, for a weapon with no range."""
    if clause.keep_ft is not None:
        return clause.keep_ft
    weapon = actor.weapon
    if weapon is None or weapon.range_ft is None:
        return None
    return weapon.range_ft[0]
