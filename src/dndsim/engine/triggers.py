"""Who is offered a reaction to a move, on every five-foot step, and in what order.

`watch_movement()` builds the audience once per move; `MovementWatch.leaving()`
offers `on_leave_reach` to each watcher a step leaves that can see the mover, in
initiative order. An opportunity attack is not implemented here: it is a gated
`on_leave_reach` handler, and the dispatcher spends the reaction
(`docs/decisions.md` § w0g3, § w3p).

`walk_provoking()` charges each step to the mover's economy, or to the
`Allowance` it was granted, moves what the mover drags with it, and stops a
mover a reaction has dropped, brought to Speed 0, moved or set crawling, or
whose route it has spoiled (`docs/decisions.md` § w2c2, § w2j2, § w3m, § w4k).

Sources: XPHB (2024) "Combat" -> Opportunity Attacks, Movement and Position.

"""

from collections.abc import Callable, Iterable, Sequence

from dndsim.core.errors import EconomyError
from dndsim.core.geometry import Cell, distance_ft, in_reach
from dndsim.core.timeline import InitiativeKey
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import apply_pending, one_event
from dndsim.engine.observers import entered, observed
from dndsim.hooks.contexts import LeaveReachContext
from dndsim.hooks.definitions import ON_ENTER_RADIUS, ON_LEAVE_REACH
from dndsim.rules.constants import CELL_SIZE_FT

__all__ = ["Allowance", "MovementWatch", "walk_provoking", "watch_movement"]


class Allowance:
    """The feet of one walk `mover` was granted, beside its turn's movement;
    none of them while its Speed is 0.

    `spared` are the creatures the walk does not provoke, `None` for everyone.
    """

    __slots__ = ("_left", "_mover", "spared")

    def __init__(
        self,
        mover: Creature,
        distance_ft: int,
        *,
        spared: tuple[Creature, ...] | None = None,
    ) -> None:
        self._mover = mover
        self._left = distance_ft
        self.spared = spared

    @property
    def movement_ft(self) -> int:
        """Feet of it left."""
        return self._left if self._mover.pace_ft else 0

    def can_move(self, distance_ft: int) -> bool:
        """Whether that many feet of it are left."""
        return distance_ft <= self.movement_ft

    def move(self, distance_ft: int) -> None:
        """Spend feet of it, or raise if they are not there."""
        if not self.can_move(distance_ft):
            raise EconomyError(
                f"moving {distance_ft} ft costs more than the {self.movement_ft} "
                f"ft left of what {self._mover.name} was granted"
            )
        self._left -= distance_ft


class _Watcher:
    """One bystander that could still react, and whether it threatens right now.

    `reach_ft` and `size` are cached for the length of one move.
    """

    __slots__ = ("creature", "reach_ft", "size", "spent", "threatening")

    def __init__(self, creature: Creature, *, threatening: bool) -> None:
        self.creature = creature
        self.reach_ft = creature.reach_ft
        self.size = creature.size
        self.threatening = threatening
        self.spent = False


class MovementWatch:
    """The audience for one creature's move, narrowed as the move goes on.

    Built by `watch_movement()` and driven by `walk_provoking()`, one call to
    `leaving()` per five-foot step. Valid for one move only. With `halts`, a
    mover at Speed 0 after an offer is offered to nobody else on that step.
    `allowance` pays for the walk in place of the mover's own movement.
    """

    __slots__ = ("_context", "_halts", "_mover", "_purse", "_watchers")

    def __init__(
        self,
        mover: Creature,
        watchers: list[_Watcher],
        *,
        halts: bool = True,
        allowance: Allowance | None = None,
    ) -> None:
        self._mover = mover
        self._purse = mover.economy if allowance is None else allowance
        self._watchers = watchers
        self._halts = halts
        # Allocated on the first offer and rebound after: most moves make none.
        self._context: LeaveReachContext | None = None

    @property
    def watching(self) -> tuple[Creature, ...]:
        """Who is still owed an offer, in the order they would be asked; a
        watcher that has spent its reaction is gone from it."""
        return tuple(watcher.creature for watcher in self._watchers)

    def leaving(self, destination: Cell, *, cost: int = 0) -> bool:
        """Offer `on_leave_reach` to every watcher this step steps out of that
        can see the mover on the square it is leaving.

        Called **before** the mover's position is updated, so the mover is
        still on `ctx.origin` while the offer resolves (`docs/decisions.md`
        § w0g3). Returns whether an offer moved the mover or set it crawling,
        which ends the route it was walking; later watchers then get no offer,
        and none once the mover cannot pay the step's `cost`.
        """
        mover = self._mover
        origin = mover.position
        size = mover.size
        pruning = False
        displaced = False
        for watcher in self._watchers:
            standing = watcher.creature.position
            now = in_reach(
                standing,
                destination,
                watcher.reach_ft,
                origin_size=watcher.size,
                destination_size=size,
            )
            if watcher.threatening and not now:
                watcher.threatening = False
                if not watcher.creature.can_see(mover):
                    continue
                crawling = _crawls(mover)
                self._offer(watcher, origin, destination)
                pruning = pruning or watcher.spent
                displaced = mover.position != origin or (
                    not crawling and _crawls(mover)
                )
                if (
                    displaced
                    or mover.is_down
                    or (
                        self._halts
                        and (
                            not self._purse.can_move(cost)
                            if cost
                            else mover.pace_ft == 0
                        )
                    )
                ):
                    # A mover this offer dropped, halted, slowed too far, moved
                    # or set crawling never takes this step; later watchers get no
                    # offer.
                    break
            else:
                watcher.threatening = now
        if pruning:
            self._watchers = [w for w in self._watchers if not w.spent]
        return displaced

    def _offer(self, watcher: _Watcher, origin: Cell, destination: Cell) -> None:
        """Hand one watcher the event and let its own handlers decide."""
        creature = watcher.creature
        context = self._context
        if context is None:
            context = self._context = LeaveReachContext(
                creature=creature,
                mover=self._mover,
                origin=origin,
                destination=destination,
            )
        else:
            context.reopen(
                creature=creature,
                mover=self._mover,
                origin=origin,
                destination=destination,
            )
        # One event: what the attack made here starts finds the Reaction spent
        # (`docs/decisions.md` § w3w).
        with one_event(creature):
            creature.dispatch(ON_LEAVE_REACH, context)
            apply_pending(context, creature, self._mover)
            context.close()
        # Asked once per offer rather than per step: the answer only changes
        # when a handler has just run, and this is the moment it just did.
        watcher.spent = not creature.dispatcher.responsive(ON_LEAVE_REACH)


def watch_movement(
    mover: Creature,
    bystanders: Iterable[Creature],
    *,
    squares: int,
    provokes: bool = True,
    halts: bool = True,
    allowance: Allowance | None = None,
) -> MovementWatch | None:
    """The audience for `mover`'s next `squares` steps, or `None` for nobody.

    `None` says that no creature in `bystanders` can react to this move however
    it goes, so the caller may put the mover on its destination in one
    assignment (`docs/decisions.md` § w0g3).

    `bystanders` is the roster; the mover is skipped, and hostility is not
    asked about (`docs/decisions.md` § w0g3). `provokes=False` returns `None`:
    the valve for movement that does not provoke: forced movement and
    teleportation (`docs/decisions.md` § w2c2).
    """
    if not provokes:
        return None
    origin = mover.position
    size = mover.size
    # The furthest any square of the route can be from its start; a bystander
    # beyond its reach plus this can never be left (`docs/decisions.md` § w0g3,
    # § w1d on footprints).
    horizon = squares * CELL_SIZE_FT
    watchers: list[_Watcher] = []
    for creature in bystanders:
        # Cheapest question first; `responsive()` empties the audience in most
        # fights.
        if creature is mover or not creature.dispatcher.responsive(ON_LEAVE_REACH):
            continue
        if creature.is_down:
            continue
        reach = creature.reach_ft
        standing = creature.position
        # `distance_ft` for the horizon, `in_reach` for the flag, never an
        # inlined Chebyshev (`docs/decisions.md` § w0g3).
        if (
            distance_ft(
                standing,
                origin,
                origin_size=creature.size,
                destination_size=size,
            )
            > reach + horizon
        ):
            continue
        watchers.append(
            _Watcher(
                creature,
                threatening=in_reach(
                    standing,
                    origin,
                    reach,
                    origin_size=creature.size,
                    destination_size=size,
                ),
            )
        )
    if not watchers:
        return None
    watchers.sort(key=_seat)
    return MovementWatch(mover, watchers, halts=halts, allowance=allowance)


def walk_provoking(
    mover: Creature,
    route: Sequence[Cell],
    bystanders: Iterable[Creature],
    *,
    provokes: bool = True,
    charge: bool = True,
    costs: Sequence[int] | None = None,
    towing: Sequence[Creature] = (),
    holding: Callable[[Creature], bool] | None = None,
    allowance: Allowance | None = None,
    passable: Callable[[int], bool] | None = None,
) -> tuple[Cell, ...]:
    """Walk `mover` along `route` square by square, provoking on the way out.

    Returns the part of the route actually walked: the whole of it unless a
    reaction dropped the mover, moved it, set it crawling, let go of one of
    `towing`, spoiled the route, or, on a walk it pays for, left it too little
    movement for the next step. It does not choose the route or dispatch `on_move`.

    Each `on_leave_reach` is offered while the mover is still on the square it
    is leaving, and the position moves afterwards (`docs/decisions.md` § w0g3);
    `on_enter_radius` once it stands on the next one, whether or not the walk
    provokes (§ w3w). With
    `charge` the walk is the mover's own: each step walked spends its cost —
    `costs[i]` for the `i`th, else `CELL_SIZE_FT` — and it raises `EconomyError`
    before anything moves when the route costs more than the mover has left,
    or when it is at Speed 0. Without it nothing is spent and Speed is not
    asked (`docs/decisions.md` § w2c2). With an `allowance` that pays, and the
    mover's own movement is left alone (§ w4k).

    Once a reaction has moved or killed somebody else, or an effect has begun
    or ended, `passable` is asked at every step whether the
    route from the index it is given can still be walked, and the walk stops
    where it stands when it cannot.

    Each of `towing` moves as the mover does, step by step, provoking nothing,
    though it enters a radius as the mover does; the walk stops before a step
    once `holding` says the mover no longer holds one of them
    (`docs/decisions.md` § w2j2).
    """
    economy = mover.economy if allowance is None else allowance
    if costs is None:
        total = CELL_SIZE_FT * len(route)
    elif len(costs) != len(route):
        raise ValueError(f"{len(costs)} step costs for a route of {len(route)} squares")
    else:
        total = sum(costs)
    if charge and route and mover.pace_ft == 0:
        raise EconomyError(
            f"{mover.name} has a Speed of 0 and cannot move; ask `pace_ft` "
            "before walking it"
        )
    if charge and not economy.can_move(total):
        raise EconomyError(
            f"{mover.name} has {economy.movement_ft} ft of movement left and "
            f"the route costs {total} ft; truncate it before walking it"
        )
    if towing:
        # What the mover drags moves with it and is never left behind.
        bystanders = [one for one in bystanders if one not in towing]
    watch = watch_movement(
        mover,
        bystanders,
        squares=len(route),
        provokes=provokes,
        halts=charge,
        allowance=allowance,
    )
    audience = mover.effects.follow_ups
    if watch is None and not observed(mover, ON_ENTER_RADIUS):
        # Nobody can react, so nothing can stop the walk: one assignment and one
        # charge for the whole route (`docs/decisions.md` § w2c2).
        if not route:
            return ()
        if charge:
            economy.move(total)
        if towing:
            _tow(mover, route[-1], towing)
        mover.position = route[-1]
        if audience is not None:
            audience.changes += 1
        return tuple(route)
    walked = []
    origins: list[Cell] = []
    left = economy.movement_ft
    changes = 0 if audience is None else audience.changes
    for index, square in enumerate(route):
        cost = CELL_SIZE_FT if costs is None else costs[index]
        if charge and left < cost:
            break
        if watch is not None and (
            watch.leaving(square, cost=cost if charge else 0) or mover.is_down
        ):
            break
        if (
            passable is not None
            and audience is not None
            and audience.changes != changes
            and not passable(index)
        ):
            break
        if charge:
            # Read again: an offer may have changed its Speed.
            left = economy.movement_ft - cost
            if left < 0:
                break
        if towing:
            if holding is not None and not all(map(holding, towing)):
                break
            origins = [creature.position for creature in towing]
            _tow(mover, square, towing)
        if charge:
            economy.move(cost)
        origin = mover.position
        mover.position = square
        walked.append(square)
        # Asked at every step: a reaction to one can set somebody watching.
        if observed(mover, ON_ENTER_RADIUS):
            crawling = _crawls(mover)
            entered((mover, origin), *zip(towing, origins, strict=False))
            if (
                mover.is_down
                or mover.position != square
                or (not crawling and _crawls(mover))
            ):
                break
            if (
                passable is not None
                and audience is not None
                and audience.changes != changes
                and not passable(index + 1)
            ):
                break
            left = economy.movement_ft
    if walked and audience is not None:
        audience.changes += 1
    return tuple(walked)


def _crawls(creature: Creature) -> bool:
    """Whether an effect `creature` holds makes each square cost it more."""
    # A loop, not `any()`: asked twice per offer (`docs/decisions.md` § w3m).
    for effect in creature.effects.active:  # noqa: SIM110
        if effect.CRAWLS:
            return True
    return False


def _tow(mover: Creature, square: Cell, towing: Sequence[Creature]) -> None:
    """Move each of `towing` by the step `mover` is about to take to `square`."""
    dx = square.x - mover.position.x
    dy = square.y - mover.position.y
    for creature in towing:
        creature.position = Cell(creature.position.x + dx, creature.position.y + dy)


def _seat(watcher: _Watcher) -> InitiativeKey:
    """Initiative order, sorted once per move (`docs/decisions.md` § w0g3)."""
    return watcher.creature.initiative
