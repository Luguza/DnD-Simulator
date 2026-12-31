"""`Effect` and `EffectStore` — what is attached to a creature, and for how long.

An `Effect` is a `HookSource` that ends, on a deadline or on its last charge;
what a second application does is its declared `Stacking`. The store attaches
and detaches through the creature and keeps the clock it was last told by a
sweep; `apply_pending()` drains a context's queued effects onto the event's
participants, or onto any creature the store's roster holds. A condition's
gain and loss are announced as well, and stores can share one `Clock`
(`docs/decisions.md` § w1c, § w2b, § w2c).

DESIGN.md § Durations.
"""

from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from enum import Enum, unique
from typing import TYPE_CHECKING, Any, ClassVar, Final, NamedTuple, Protocol

from dndsim.core.errors import EngineAssemblyError, FeatureContractError
from dndsim.core.log import EventLog
from dndsim.core.timeline import Duration, Expiry, TimeKey
from dndsim.creatures.stats import Weapon
from dndsim.hooks.contexts import (
    Combatant,
    ConditionContext,
    Context,
    EffectContext,
    Spell,
)
from dndsim.hooks.contexts import Effect as AnyEffect
from dndsim.hooks.definitions import (
    ON_CONDITION_GAINED,
    ON_CONDITION_LOST,
    ON_EFFECT_APPLIED,
    ON_EFFECT_EXPIRED,
)
from dndsim.hooks.registry import HookSpec
from dndsim.hooks.source import HookSource
from dndsim.rules.enums import Ability, Condition, MovementRule, SaveRepeat

if TYPE_CHECKING:
    from dndsim.creatures.creature import Creature

__all__ = [
    "EFFECT_APPLIED",
    "EFFECT_ENDED",
    "Clock",
    "Effect",
    "EffectStore",
    "FollowUps",
    "Holder",
    "RepeatSave",
    "Roster",
    "Stacking",
    "apply_pending",
    "one_event",
]

EFFECT_APPLIED: Final = "effect_applied"
"""`(EFFECT_APPLIED, creature, effect)`, at every level: an effect attached.
A refresh of one already held writes nothing."""

EFFECT_ENDED: Final = "effect_ended"
"""`(EFFECT_ENDED, creature, effect)`, at every level: an effect removed."""


@unique
class Stacking(Enum):
    """What a second application of the same effect does to the first.

    The closed set DESIGN.md § Durations names. `STACK` is the only member under
    which a creature holds two of one effect at once.
    """

    REFRESH = "refresh"
    """The incumbent's deadline is recomputed and nothing new attaches — Rage
    re-entered. It keeps the first `caster`, whoever applied the second
    (`docs/decisions.md` § w3e)."""

    STACK = "stack"
    """Both are held, independently, each with its own deadline and charges."""

    UNIQUE_PER_SOURCE = "unique_per_source"
    """One per caster: a second Hunter's Mark from the same ranger refreshes,
    one from a different ranger attaches beside it."""

    REJECT = "reject"
    """A second application does nothing at all and says so by landing
    nothing."""


class Holder(Combatant, Protocol):
    """A creature as its own effects need it: a `Combatant` that can be attached
    to and holds a store.

    A protocol because importing `Creature` here would be a cycle.
    """

    @property
    def effects(self) -> "EffectStore": ...

    def attach(self, source: HookSource) -> None: ...

    def detach(self, source: HookSource) -> None: ...

    def dispatch(self, spec: HookSpec, ctx: Context) -> None: ...

    def listens_to(self, spec: HookSpec) -> bool: ...

    def drop_held(self) -> None: ...

    def mute(self, muted: Callable[[HookSource], bool] | None) -> None: ...


class Roster(Protocol):
    """The encounter a creature is seated in, as the creature asks it: who
    else is there, on which side, and what stands between
    (`docs/decisions.md` § w2c, § w3p)."""

    def holder(self, combatant: Combatant) -> Holder | None: ...

    def allied(self, one: Combatant, other: Combatant) -> bool | None:
        """Whether the two are on one side; `None` unless both are seated."""
        ...

    def near(self, combatant: Combatant, distance_ft: int) -> tuple[Combatant, ...]:
        """Every other living creature seated within `distance_ft`."""
        ...

    def in_line_of_sight(self, one: Combatant, other: Combatant) -> bool: ...

    def has_taken_turn(self, combatant: Combatant) -> bool: ...


class FollowUps(AbstractContextManager[None], Protocol):
    """An encounter's queue of what its handlers asked for, which waits while
    an event is open: between `begin()` and `end()`, or in a `with` block; and
    who in that encounter observes what, and how often it has changed."""

    changes: int
    """How often somebody has moved or died, or an effect has begun or ended:
    what a walk under way planned with."""

    @property
    def observed(self) -> Mapping[HookSpec, int]:
        """How many seated creatures listen to each observed hook, by hook;
        one nobody listens to is absent."""
        ...

    def observers(self, spec: HookSpec) -> "list[Creature]":
        """The seated creatures that could answer `spec` now, in initiative
        order."""
        ...

    def begin(self) -> None: ...

    def end(self) -> None: ...

    def settle(self) -> None:
        """Resolve what was asked, unless an event is still open."""
        ...


class RepeatSave(NamedTuple):
    """A save-ends effect's saving throw: what is rolled against what, and at
    which of the holder's turn boundaries (DESIGN.md § Buffs and debuffs).
    `spell` is the spell whose save it is, when it is one's."""

    ability: Ability
    dc: int
    when: SaveRepeat
    spell: Spell | None = None


class Effect(HookSource):
    """Something attached to a creature that ends.

    `duration` and `charges` are independent and either may be absent; with
    both it ends on whichever runs out first, and with neither it lasts until
    something removes it (DESIGN.md § Durations).

    `expiry` is `None` until applied: the store resolves `duration` against
    its clock.
    """

    __slots__ = (
        "_resolved_at",
        "_resolved_for",
        "_store",
        "caster",
        "charges",
        "duration",
        "expiry",
        "repeat_save",
    )

    STACKING: ClassVar[Stacking] = Stacking.REFRESH
    """What a second application does. Declared per class (`Stacking`)."""

    CONDITION: ClassVar[Condition | None] = None
    """The condition this effect is the behaviour of, or `None` for an effect
    that is not one; `conditions/` declares it (`docs/decisions.md` § w2b)."""

    CONDITIONS: ClassVar[frozenset[Condition]] = frozenset()
    """`CONDITION` and that of every class this one extends, which is every
    condition its holder has. Derived per class; never declared."""

    REQUIRES_SIGHT: ClassVar[bool] = False
    """Whether its rules text requires its `caster` to see its target."""

    INCAPACITATES: ClassVar[bool] = False
    """Whether holding it denies every Action, Bonus Action and Reaction."""

    SPEED_ZERO: ClassVar[bool] = False
    """Whether holding it sets Speed to 0, ahead of every adjustment."""

    SPEED_HALVED: ClassVar[bool] = False
    """Whether holding it halves Speed and every special speed, after what is
    added to them (`docs/decisions.md` § w4l)."""

    SPEED_DOUBLED: ClassVar[bool] = False
    """Whether holding it doubles them, as `SPEED_HALVED` halves them."""

    FLIES_TIMES_SPEED: ClassVar[int] = 0
    """How many times its Speed now is the Fly Speed holding it gives; 0 for
    one that gives none, or one in feet, as `fly_speed_ft` does."""

    CRAWLS: ClassVar[bool] = False
    """Whether holding it makes every foot of movement cost an extra foot."""

    NO_APPROACH: ClassVar[bool] = False
    """Whether holding it forbids moving willingly closer to its `caster`."""

    MOVEMENT_RULES: ClassVar[frozenset[MovementRule]] = frozenset()
    """The rules of movement holding it excepts its holder from."""

    SUPPRESSES: ClassVar[bool] = False
    """Whether it overrides `suppresses()`. Derived per class; never declared."""

    LENGTHENS_REACH: ClassVar[bool] = False
    """Whether it overrides `reach_bonus_ft()`. Derived like `SUPPRESSES`."""

    CHANGES_PACE: ClassVar[bool] = False
    """Whether it bears on how far its holder moves in a turn. Derived like
    `SUPPRESSES`."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.SUPPRESSES = cls.suppresses is not Effect.suppresses
        cls.LENGTHENS_REACH = cls.reach_bonus_ft is not Effect.reach_bonus_ft
        cls.CHANGES_PACE = (
            cls.SPEED_ZERO
            or cls.SPEED_HALVED
            or cls.SPEED_DOUBLED
            or cls.FLIES_TIMES_SPEED > 0
            or cls.CRAWLS
            or cls.speed_change_ft is not Effect.speed_change_ft
            or cls.fly_speed_ft is not Effect.fly_speed_ft
        )
        named = (vars(klass).get("CONDITION") for klass in cls.__mro__)
        cls.CONDITIONS = frozenset(one for one in named if one is not None)

    def __init__(
        self,
        owner: Combatant,
        *,
        duration: Duration | None = None,
        charges: int | None = None,
        caster: Combatant | None = None,
        repeat_save: RepeatSave | None = None,
    ) -> None:
        super().__init__(owner)
        if charges is not None and charges < 1:
            raise ValueError(
                f"{type(self).ID} was applied with {charges} charges, which is "
                "an effect that is over before it starts; charges=None is how "
                "an effect that does not count them is written"
            )
        if self.STACKING is Stacking.UNIQUE_PER_SOURCE and caster is None:
            raise ValueError(
                f"{type(self).ID} stacks UNIQUE_PER_SOURCE and was applied with "
                "no caster, so there is no source for it to be unique per"
            )
        self.duration = duration
        self.charges = charges
        self.caster = caster
        self.repeat_save = repeat_save
        self.expiry: Expiry | None = None
        self._store: EffectStore | None = None
        # What `expiry` was last resolved from; see `refresh()`.
        self._resolved_at: TimeKey | None = None
        self._resolved_for: Duration | None = None

    @property
    def name(self) -> str:
        """The class's provenance `ID`; satisfies the `Effect` protocol."""
        return type(self).ID

    @property
    def key(self) -> object:
        """What a second application is compared against.

        The class under every policy but `UNIQUE_PER_SOURCE`, which adds the
        caster.
        """
        if self.STACKING is Stacking.UNIQUE_PER_SOURCE:
            return (type(self), self.caster)
        return type(self)

    @property
    def speed_change_ft(self) -> int:
        """How many feet holding it adds to Speed and to every special speed,
        negative to take them off; 0 unless overridden."""
        return 0

    @property
    def fly_speed_ft(self) -> int:
        """The Fly Speed holding it gives, before any `speed_change_ft`, so
        one equal to its holder's Speed is the stat block's; 0 unless
        overridden."""
        return 0

    @property
    def swim_speed_ft(self) -> int:
        """The Swim Speed holding it gives, as `fly_speed_ft` is given."""
        return 0

    @property
    def hands_filled(self) -> int:
        """How many of its holder's hands it fills; 0 unless overridden."""
        return 0

    def reach_bonus_ft(self, weapon: Weapon) -> int:
        """How many feet holding it adds to the reach of a melee attack with
        `weapon`; 0 unless overridden."""
        return 0

    def suppresses(self, other: AnyEffect) -> bool:
        """Whether `other`, held by the same creature, does nothing now.

        Asked again each time it matters, so the answer may follow who stands
        where. False unless overridden (`docs/decisions.md` § w3v).
        """
        return False

    @property
    def blindsight_ft(self) -> int:
        """The range of the Blindsight holding it gives; 0 unless overridden."""
        return 0

    @property
    def sees_invisible_ft(self) -> int:
        """How far holding it lets its holder see Invisible creatures, as
        Truesight does; 0 unless overridden."""
        return 0

    def holder_fell(self) -> None:
        """Called once a drop to 0 hit points has left its holder dead or
        Unconscious, which nothing can prevent any more. Does nothing unless
        overridden."""

    def refresh(self) -> None:
        """Recompute the deadline against the store's clock as it reads now.
        Raises `EngineAssemblyError` if the effect is not attached."""
        store = self._require_store("refreshed")
        duration = self.duration
        now = store.now
        # The same duration against the same clock resolves to the same expiry,
        # and a store's clock moves only by a sweep replacing it.
        if now is self._resolved_at and duration is self._resolved_for:
            return
        self._resolved_at = now
        self._resolved_for = duration
        self.expiry = None if duration is None else duration.resolve(now)

    def consume(self, charges: int = 1) -> int:
        """Spend charges, ending the effect when the last one goes.

        Returns what is left. Raises `ValueError` for an effect without charges
        or for more charges than remain.
        """
        store = self._require_store("consumed")
        if self.charges is None:
            raise ValueError(
                f"{type(self).ID} counts no charges, so there is nothing to "
                "consume; it ends on its deadline or when something removes it"
            )
        if charges < 1 or charges > self.charges:
            raise ValueError(
                f"{type(self).ID} has {self.charges} charge(s) and {charges} "
                "were consumed"
            )
        self.charges -= charges
        if not self.charges:
            store.remove(self)
        return self.charges

    def _require_store(self, verb: str) -> "EffectStore":
        store = self._store
        if store is None:
            raise EngineAssemblyError(
                f"{type(self).ID} was {verb} while attached to nothing. An "
                "effect is applied through a creature's EffectStore, which is "
                "what holds the clock this reads and the creature it detaches "
                "from."
            )
        return store


class Clock:
    """The time a set of stores reads, and which of them hold anything.

    `expire_before()` and `expire_after()` set the time and sweep only the
    stores holding an effect (`docs/decisions.md` § w2c). Nothing else moves
    the time.
    """

    __slots__ = ("_holding", "_now")

    def __init__(self, now: TimeKey) -> None:
        self._now = now
        self._holding: list[EffectStore] = []

    @property
    def now(self) -> TimeKey:
        return self._now

    def expire_before(self, now: TimeKey) -> None:
        """Set the time to `now`, and drop from every store what is due to end
        before `now`'s handlers run."""
        self._now = now
        if self._holding:
            for store in tuple(self._holding):
                store._sweep(now, through=False)

    def expire_after(self, now: TimeKey) -> None:
        """Set the time to `now`, and drop from every store what is due to end
        once `now`'s handlers have run."""
        self._now = now
        if self._holding:
            for store in tuple(self._holding):
                store._sweep(now, through=True)


class EffectStore:
    """One creature's attached effects: what is on it, and what ends when.

    One per creature. Attaching and detaching go through the holder, so its
    ownership check applies to an effect too (`docs/decisions.md` § w1c).
    `log`, `roster` and `follow_ups` are `None` unless set: what it writes to,
    where it finds a creature an event does not carry, and the queue its own
    events hold open.
    """

    __slots__ = (
        "_clock",
        "_held",
        "_holder",
        "_judging",
        "_lengthening",
        "_pacing",
        "_suppressors",
        "follow_ups",
        "log",
        "roster",
    )

    def __init__(self, holder: Holder, *, now: TimeKey) -> None:
        self._holder = holder
        self._held: list[Effect] = []
        # Those of `_held` that `SUPPRESSES`, that `LENGTHENS_REACH` and that
        # `CHANGES_PACE`, so that the hot path asks nothing of the rest.
        self._suppressors: list[Effect] = []
        self._lengthening: list[Effect] = []
        self._pacing: list[Effect] = []
        # The effects `suppressed()` is being asked about right now.
        self._judging: list[Effect] = []
        self._clock = Clock(now)
        self.log: EventLog | None = None
        self.roster: Roster | None = None
        self.follow_ups: FollowUps | None = None

    @property
    def now(self) -> TimeKey:
        """The time on this store's clock. Moved only by a sweep."""
        return self._clock.now

    @property
    def clock(self) -> Clock:
        return self._clock

    def join(self, clock: Clock) -> None:
        """Read `clock` from now on, as every store in one encounter does."""
        old = self._clock
        if old is clock:
            return
        if self._held:
            old._holding.remove(self)
            clock._holding.append(self)
        self._clock = clock

    def __iter__(self) -> Iterator[Effect]:
        """Every effect held, a suppressed one included."""
        return iter(self._held)

    @property
    def active(self) -> Sequence[Effect]:
        """The effects held that nothing suppresses: those that do something."""
        if not self._suppressors:
            return self._held
        return [held for held in self._held if not self.suppressed(held)]

    @property
    def pacing(self) -> Sequence[Effect]:
        """Those of `active` that `CHANGES_PACE`."""
        if not self._suppressors:
            return self._pacing
        return [held for held in self._pacing if not self.suppressed(held)]

    def suppressed(self, source: HookSource) -> bool:
        """Whether `source` is an effect that another one held, itself not
        suppressed, suppresses now. It is still held: its deadline runs and its
        repeat save is rolled."""
        judging = self._judging
        # An answer that turns on itself, as two creatures each hidden from the
        # other's sight can give, takes the effect in question as active.
        if not isinstance(source, Effect) or source in judging:
            return False
        judging.append(source)
        try:
            return any(
                other is not source
                and other.suppresses(source)
                and not self.suppressed(other)
                for other in self._suppressors
            )
        finally:
            judging.pop()

    def reach_bonus_ft(self, weapon: Weapon) -> int:
        """How many feet the effects held add to the reach of `weapon`."""
        return sum(
            effect.reach_bonus_ft(weapon)
            for effect in self._lengthening
            if not self.suppressed(effect)
        )

    def __len__(self) -> int:
        return len(self._held)

    def apply(self, effect: Effect) -> Effect | None:
        """Put `effect` on this creature, and return what is in force.

        The return is the incumbent when one absorbed the application and
        `None` when it did not land — `REJECT` refusing it, or an
        `on_effect_applied` handler vetoing it.

        The incumbent is looked up again after the dispatch, which may have
        removed or applied one (`docs/decisions.md` § w1c). Until then nobody
        knows it, so an `on_effect_applied` handler is handed the application
        and never what is already held (`docs/decisions.md` § w3e).
        """
        with one_event(self._holder):
            return self._apply(effect)

    def _apply(self, effect: Effect) -> Effect | None:
        if self._incumbent(effect) is not None and effect.STACKING is Stacking.REJECT:
            return None
        if not self._announce(ON_EFFECT_APPLIED, effect, vetoable=True):
            return None
        incumbent = self._incumbent(effect)
        if incumbent is None:
            self._holder.attach(effect)
            effect._store = self
            effect.refresh()
            held = self._held
            if not held:
                self._clock._holding.append(self)
            held.append(effect)
            if self.follow_ups is not None:
                self.follow_ups.changes += 1
            if effect.LENGTHENS_REACH:
                self._lengthening.append(effect)
            if effect.CHANGES_PACE:
                self._pacing.append(effect)
            if effect.SUPPRESSES:
                self._suppressors.append(effect)
                self._holder.mute(self.suppressed)
            log = self.log
            if log is not None:
                log.write((EFFECT_APPLIED, self._holder.name, effect.name))
            condition = effect.CONDITION
            if condition is not None and not self._holds(condition, besides=effect):
                self._announce_condition(ON_CONDITION_GAINED, condition)
            return effect
        if effect.STACKING is Stacking.REJECT:
            return None
        incumbent.duration = effect.duration
        incumbent.charges = effect.charges
        incumbent.refresh()
        return incumbent

    def remove(self, effect: Effect) -> None:
        """Take `effect` off this creature — expired, consumed, or dispelled.

        Ordering: the store lets go before `on_effect_expired` fires and the
        creature detaches after it, so a handler sees the effect no longer held
        but its own handlers still attached (`docs/decisions.md` § w1c). A
        condition's loss is announced after the detach. Raises `ValueError` for
        an effect this store does not hold.
        """
        if effect._store is not self:
            raise ValueError(
                f"{effect.name} is not attached to {self._holder.name} and "
                "cannot be removed from it — it has expired already, or it "
                "belongs to somebody else"
            )
        with one_event(self._holder):
            self._remove(effect)

    def _remove(self, effect: Effect) -> None:
        held = self._held
        held.remove(effect)
        if not held:
            self._clock._holding.remove(self)
        if self.follow_ups is not None:
            self.follow_ups.changes += 1
        if effect.LENGTHENS_REACH:
            self._lengthening.remove(effect)
        if effect.CHANGES_PACE:
            self._pacing.remove(effect)
        if effect.SUPPRESSES:
            self._suppressors.remove(effect)
            if not self._suppressors:
                self._holder.mute(None)
        effect._store = None
        log = self.log
        if log is not None:
            log.write((EFFECT_ENDED, self._holder.name, effect.name))
        self._announce(ON_EFFECT_EXPIRED, effect, vetoable=False)
        self._holder.detach(effect)
        condition = effect.CONDITION
        if condition is not None and not self._holds(condition, besides=None):
            self._announce_condition(ON_CONDITION_LOST, condition)

    def expire_before(self, now: TimeKey) -> None:
        """`Clock.expire_before()` on the clock this store reads, which sweeps
        every store reading it, not this one alone."""
        self._clock.expire_before(now)

    def expire_after(self, now: TimeKey) -> None:
        """`Clock.expire_after()` on the clock this store reads, which sweeps
        every store reading it, not this one alone."""
        self._clock.expire_after(now)

    def _sweep(self, now: TimeKey, *, through: bool) -> None:
        expired: list[Effect] = []
        # A loop, not a comprehension, for the hot path (`docs/decisions.md` § w3x).
        for held in self._held:
            expiry = held.expiry
            if expiry is not None and (
                expiry.expires_after(now) if through else expiry.expires_before(now)
            ):
                expired.append(held)
        for effect in expired:
            # An earlier effect's `on_effect_expired` handler may have removed
            # this one already; removing it twice fires its hook twice.
            if effect._store is self:
                self.remove(effect)

    def _announce(self, spec: HookSpec, effect: Effect, *, vetoable: bool) -> bool:
        """Dispatch one of the two effect hooks, and say whether to go ahead.

        Returns `False` when a vetoable dispatch was vetoed; a veto of a
        non-vetoable one raises `FeatureContractError` (`docs/decisions.md`
        § w1c).
        """
        ctx = EffectContext(creature=self._holder, effect=effect)
        self._holder.dispatch(spec, ctx)
        apply_pending(ctx, self._holder)
        reason = ctx.veto_reason
        ctx.close()
        if reason is not None and not vetoable:
            raise FeatureContractError(
                f"{reason} vetoed {effect.name} expiring, which cannot be "
                "honoured: a deadline is a position on the clock and the clock "
                "has passed it. A feature that means to keep an effect alive "
                "refreshes it."
            )
        return reason is None

    def _holds(self, condition: Condition, *, besides: Effect | None) -> bool:
        """Whether an effect other than `besides` already carries `condition`.

        A gain or a loss is of the condition, not of one effect carrying it
        (`docs/decisions.md` § w2b).
        """
        return any(
            held.CONDITION is condition and held is not besides for held in self._held
        )

    def _announce_condition(self, spec: HookSpec, condition: Condition) -> None:
        """Dispatch `on_condition_gained` or `on_condition_lost`, then apply
        what it queued and drop what it said to drop.

        Neither hook is vetoable: a veto raises `FeatureContractError`
        (`docs/decisions.md` § w2b).
        """
        holder = self._holder
        ctx = ConditionContext(creature=holder, condition=condition)
        holder.dispatch(spec, ctx)
        reason = ctx.veto_reason
        drops = ctx.drops_held
        if reason is not None:
            ctx.close()
            raise FeatureContractError(
                f"{reason} vetoed {spec.name} for {condition.value}, which "
                "reports a condition already held or already gone. A feature "
                "that means to stop a condition landing vetoes "
                "on_effect_applied."
            )
        apply_pending(ctx, holder)
        ctx.close()
        if drops:
            holder.drop_held()

    def _incumbent(self, effect: Effect) -> Effect | None:
        if effect.STACKING is Stacking.STACK:
            return None
        key = effect.key
        return next((held for held in self._held if held.key == key), None)


def one_event(creature: Holder) -> AbstractContextManager[None]:
    """A `with` block that is one event: what handlers ask for inside it
    happens after it. Nothing in particular for a creature in no encounter."""
    follow_ups = creature.effects.follow_ups
    return nullcontext() if follow_ups is None else follow_ups


def apply_pending(ctx: Context, *among: Holder | None) -> None:
    """Apply everything `ctx`'s handlers queued, to the creature each named,
    then resolve the follow-ups they asked for unless an event is still open.

    `among` is the participants of the event the caller owns; each queued
    target is matched by identity against them, then looked up on the first
    participant's roster. Raises `EngineAssemblyError` for a target neither
    finds and `FeatureContractError` for a queued item that is not an
    `Effect`. Clears the queue.
    """
    # The private list: `ctx.pending_effects` builds a tuple per call, and most
    # calls find the queue empty.
    pending = ctx._pending
    follow_ups: FollowUps | None = None
    for one in among:
        if one is not None:
            follow_ups = one.effects.follow_ups
            if follow_ups is not None:
                break
    if pending:
        with nullcontext() if follow_ups is None else follow_ups:
            _apply_queued(ctx, among)
    if follow_ups is not None:
        follow_ups.settle()


def _apply_queued(ctx: Context, among: tuple[Holder | None, ...]) -> None:
    """Apply `ctx`'s queued effects, as one event."""
    pending = ctx._pending
    for target, queued, source in pending:
        holder = next((one for one in among if one is target), None)
        if holder is None:
            holder = _on_roster(target, among)
        if holder is None:
            raise EngineAssemblyError(
                f"{type(ctx).__name__} queued {queued.name} onto "
                f"{target.name}, which is not one of this event's participants "
                "and is on no roster they are seated on. A creature outside an "
                "encounter can only be reached by an event it takes part in."
            )
        if not isinstance(queued, Effect):
            raise FeatureContractError(
                f"{type(ctx).__name__} queued {queued.name}, which is not an "
                "Effect. `hooks/contexts.py`'s protocol asks only for a name, "
                "because that is all a context reads; what lands on a creature "
                "is `creatures/effects.py`'s class."
            )
        log = holder.effects.log
        if log is None or not log.full:
            holder.effects.apply(queued)
        else:
            with log.attributed(source):
                holder.effects.apply(queued)
    pending.clear()


def _on_roster(target: Combatant, among: tuple[Holder | None, ...]) -> Holder | None:
    """`target`'s holder, as the first seated participant's roster finds it."""
    for one in among:
        if one is not None:
            roster = one.effects.roster
            if roster is not None:
                return roster.holder(target)
    return None
