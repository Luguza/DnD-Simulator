"""`Apl` — the action priority list: one flat ordered list, compiled at load,
asked by the turn loop as its `Policy` and by the dispatcher as its `Gate`.

`Entry` is one row as written; an `Apl` is built from entries or from YAML,
serialises back, and hashes canonically. `bind()` gives a creature its own
copy over a namespace of its own (DESIGN.md § APL and mid-attack decisions,
§ Reactions in the APL; `docs/decisions.md` § w2e).
"""

import difflib
import hashlib
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final
from weakref import WeakKeyDictionary

import yaml

from dndsim.actions.attack import Attack, LightAttack
from dndsim.actions.base import Action
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage
from dndsim.actions.dodge import Dodge
from dndsim.actions.move import Move, Retreat, Walk
from dndsim.actions.opportunity_attack import OPTIONS, OpportunityAttack
from dndsim.actions.pick_up import PickUpWeapon
from dndsim.actions.routine import Routine
from dndsim.actions.stabilize import Stabilize
from dndsim.actions.stand_up import StandUp
from dndsim.actions.unarmed import (
    EscapeGrapple,
    Grapple,
    ReleaseGrapple,
    ShoveDown,
    ShovePush,
    UnarmedStrike,
)
from dndsim.apl.expr import (
    AplLoadError,
    Compiled,
    MoveClause,
    MoveMode,
    compile_condition,
    compile_move,
    compile_selector,
)
from dndsim.apl.namespace import Namespace, TriggerProxy, build_namespace
from dndsim.apl.schema import Kind, NamespaceSchema
from dndsim.core.errors import EngineAssemblyError
from dndsim.core.geometry import distance_ft, in_reach
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.params import Param, compile_with
from dndsim.hooks.contexts import (
    NO_CHOICES,
    Combatant,
    Context,
    LeaveReachContext,
)
from dndsim.hooks.source import HookSource

__all__ = [
    "BEST_SCORED",
    "COMMANDS",
    "COMMAND_IDS",
    "DEFAULT_MOVE",
    "ENTRY_KEYS",
    "Apl",
    "CompiledEntry",
    "Entry",
    "unprovided",
]

BEST_SCORED: Final = "best_scored"
"""Reserved: take the highest-scoring offered action (DESIGN.md
§ `best_scored`; `docs/decisions.md` § w2e)."""

COMMANDS: Final[tuple[type[Action[Any]], ...]] = (
    Attack,
    LightAttack,
    Dash,
    Disengage,
    Dodge,
    PickUpWeapon,
    Routine,
    Stabilize,
    OpportunityAttack,
    Walk,
    UnarmedStrike,
    Grapple,
    ShoveDown,
    ShovePush,
    EscapeGrapple,
    ReleaseGrapple,
    StandUp,
)
"""The Commands in `actions/`, which no feature has to provide."""

COMMAND_IDS: Final = frozenset(command.ID for command in COMMANDS)


DEFAULT_MOVE: Final = "toward nearest of enemies until in_reach"
"""What a list with no `move:` clause anywhere does when nothing else is
taken (DESIGN.md § APL)."""

ENTRY_KEYS: Final = ("action", "if", "target", "move", "with")
"""The keys an APL entry may carry, in the order `to_mapping()` writes them."""

WEAPON_PARAM: Final = "weapon"
"""The `with:` parameter naming the weapon an attack is made with, by the name
the XPHB prints; a name, not an expression (`docs/decisions.md` § w2k)."""

_ARMED: Final = frozenset({Attack.ID, LightAttack.ID})

OPTION_PARAM: Final = "option"
"""The `with:` parameter naming which option of an opportunity attack an
entry takes; a name, not an expression (`docs/decisions.md` § w3m)."""

OPPORTUNITY_OPTIONS: Final = tuple(option.OPTION for option in OPTIONS)
"""The closed vocabulary of `with: option:`, the Damage option first."""


@dataclass(frozen=True, slots=True)
class Entry:
    """One row as written: an action id, up to three clauses of text, and the
    `with:` parameters, each an expression, in the order written."""

    action: str
    if_: str | None = None
    target: str | None = None
    move: str | None = None
    with_: tuple[tuple[str, str], ...] = ()

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> "Entry":
        """Read a row of a parsed `apl:` list. Raises `AplLoadError` for an
        unknown key, with a suggestion, or a value that is not text."""
        for key in row:
            if key not in ENTRY_KEYS:
                close = difflib.get_close_matches(str(key), ENTRY_KEYS, n=1)
                hint = f"; did you mean {close[0]!r}?" if close else ""
                raise AplLoadError(f"unknown APL entry key {key!r}{hint}")
        if "action" not in row:
            raise AplLoadError(f"an APL entry names its action: {dict(row)!r}")
        for key, value in row.items():
            if key != "with" and not isinstance(value, str):
                raise AplLoadError(f"APL entry {key} is text, got {value!r}")
        return cls(
            row["action"],
            row.get("if"),
            row.get("target"),
            row.get("move"),
            _params(row.get("with", {})),
        )

    def to_mapping(self) -> dict[str, Any]:
        """The row as written, without the clauses it leaves out."""
        values = (self.action, self.if_, self.target, self.move, dict(self.with_))
        return {
            key: value for key, value in zip(ENTRY_KEYS, values, strict=True) if value
        }


def _params(written: Any) -> tuple[tuple[str, str], ...]:
    """A `with:` mapping as `(name, expression)` pairs; a number written bare
    is the expression of itself. Raises `AplLoadError` for anything else."""
    if not isinstance(written, Mapping):
        raise AplLoadError(f"APL entry with: is a mapping, got {written!r}")
    pairs: list[tuple[str, str]] = []
    for name, value in written.items():
        if not isinstance(name, str) or isinstance(value, bool):
            raise AplLoadError(f"APL entry with: {name!r}: {value!r} is not a param")
        if not isinstance(value, str | int | float):
            raise AplLoadError(f"APL entry with: {name} is text, got {value!r}")
        pairs.append((name, str(value)))
    return tuple(pairs)


@dataclass(frozen=True, slots=True)
class CompiledEntry:
    """One row compiled: the action, its clauses as callables of a
    `Namespace`, and the gate id it answers."""

    action: str
    condition: Callable[[Namespace], Any]
    if_: Compiled | None
    target: Compiled | None
    move: MoveClause | None
    gate: str
    params: tuple[tuple[str, Compiled], ...] = ()
    reads_target: bool = False
    weapon: str | None = None
    option: str | None = None
    """The `with: option:` named; `None` on an `opportunity_attack` entry is
    the Damage option."""


def _always(ns: Namespace) -> bool:
    return True


class Apl:
    """A compiled action priority list.

    Built from `entries` against `schema`; every action id must be in
    `actions` (the Commands, the reserved id and whatever the caller adds),
    `params` declares what an action's `with:` may pass, by action id, and
    `gates` maps an action id to the gate id a feature declares under it
    when the two differ. Raises `AplLoadError` at construction for anything
    that cannot be compiled. Equal, and hashed, by its entries alone.

    Unbound, it can be inspected and serialised; `bind()` returns the copy a
    creature is asked through.
    """

    __slots__ = (
        "_compiled",
        "_under_gate",
        "_default_move",
        "_entries",
        "_namespace",
        "_owner",
        "_schema",
    )

    def __init__(
        self,
        entries: Iterable[Entry],
        *,
        schema: NamespaceSchema | None = None,
        actions: Iterable[str] = (),
        params: Mapping[str, Iterable[Param]] | None = None,
        gates: Mapping[str, str] | None = None,
    ) -> None:
        self._entries = tuple(entries)
        self._schema = NamespaceSchema() if schema is None else schema
        vocabulary = COMMAND_IDS | {BEST_SCORED} | frozenset(actions)
        gates = {} if gates is None else gates
        params = {} if params is None else params
        self._compiled = tuple(
            _compile_entry(
                entry, self._schema, vocabulary, gates, params.get(entry.action, ())
            )
            for entry in self._entries
        )
        by_gate: dict[str, list[CompiledEntry]] = {}
        for compiled in self._compiled:
            by_gate.setdefault(compiled.gate, []).append(compiled)
        self._under_gate = {gate: tuple(found) for gate, found in by_gate.items()}
        self._default_move = (
            None
            if any(entry.move for entry in self._entries)
            else compile_move(DEFAULT_MOVE, self._schema)
        )
        self._namespace: Namespace | None = None
        self._owner: Creature | None = None

    # --- reading and writing it -------------------------------------------

    @classmethod
    def from_yaml(cls, text: str, **kwargs: Any) -> "Apl":
        """Parse an `apl:` list. Takes `__init__`'s keywords."""
        rows = yaml.safe_load(text)
        if not isinstance(rows, list):
            raise AplLoadError(f"an APL is a list of entries, got {rows!r}")
        for row in rows:
            if not isinstance(row, dict):
                raise AplLoadError(f"an APL entry is a mapping, got {row!r}")
        return cls((Entry.from_mapping(row) for row in rows), **kwargs)

    def to_yaml(self) -> str:
        """The list as YAML, one entry per item, keys in `Entry`'s order."""
        rows = [entry.to_mapping() for entry in self._entries]
        return yaml.safe_dump(rows, sort_keys=False, default_flow_style=False)

    @property
    def canonical_hash(self) -> str:
        """SHA-256 of the entries in a canonical JSON form."""
        rows = [entry.to_mapping() for entry in self._entries]
        for row in rows:
            if "with" in row:
                # Ordered pairs, as `==` compares them; a mapping would sort.
                row["with"] = [list(pair) for pair in row["with"].items()]
        canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()

    @property
    def entries(self) -> tuple[Entry, ...]:
        return self._entries

    @property
    def compiled(self) -> tuple[CompiledEntry, ...]:
        return self._compiled

    @property
    def weapons(self) -> frozenset[str]:
        """Every weapon an entry's `with: weapon:` names."""
        return frozenset(
            compiled.weapon
            for compiled in self._compiled
            if compiled.weapon is not None
        )

    @property
    def reads(self) -> frozenset[str]:
        """Every namespace path any clause reads."""
        paths: set[str] = set()
        for compiled in self._compiled:
            if compiled.if_ is not None:
                paths |= compiled.if_.reads
            if compiled.target is not None:
                paths |= compiled.target.reads
            if compiled.move is not None and compiled.move.selector is not None:
                paths |= compiled.move.selector.reads
            for _, param in compiled.params:
                paths |= param.reads
        return frozenset(paths)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Apl) and other._entries == self._entries

    def __hash__(self) -> int:
        return hash(self._entries)

    def __repr__(self) -> str:
        return f"<Apl of {len(self._entries)} entries>"

    # --- binding it to a creature -----------------------------------------

    def bind(self, owner: Creature, world: World) -> "Apl":
        """This list as `owner`'s, in `world`: a copy sharing the compiled
        clauses, over a namespace of its own."""
        bound = object.__new__(Apl)
        bound._entries = self._entries
        bound._schema = self._schema
        bound._compiled = self._compiled
        bound._under_gate = self._under_gate
        bound._default_move = self._default_move
        bound._namespace = build_namespace(self._schema, owner, world)
        bound._owner = owner
        _ROOTS[owner] = bound._namespace.trigger
        return bound

    def _actor(self) -> Creature:
        owner = self._owner
        if owner is None:
            raise EngineAssemblyError(
                "this APL is not bound to a creature; bind() it before asking it"
            )
        return owner

    @property
    def namespace(self) -> Namespace:
        """The roots the engine binds `target` and `trigger` on."""
        namespace = self._namespace
        if namespace is None:
            raise EngineAssemblyError(
                "this APL is not bound to a creature; bind() it before asking it"
            )
        return namespace

    # --- the questions it answers ------------------------------------------

    def first(self, offered: frozenset[str]) -> CompiledEntry | None:
        """The first entry whose action is in `offered` and whose `if:`
        passes."""
        namespace = self._namespace
        if namespace is None:
            namespace = self.namespace
        for entry in self._compiled:
            if entry.action not in offered:
                continue
            if entry.reads_target:
                _aim(entry, namespace, ())
            if entry.condition(namespace):
                return entry
        return None

    def walk(self, entry: CompiledEntry) -> Walk | None:
        """The walk `entry`'s `move:` clause asks for, or `None` when it has
        none, holds, or has nowhere legal to go."""
        clause = entry.move
        if clause is None:
            return None
        return _walk(clause, self.namespace, self._actor())

    def target(self, entry: CompiledEntry) -> Creature | None:
        """The creature `entry`'s `target:` clause picks, bound on `target`;
        `None` for a clause that picks nobody, and for an entry with no
        clause, whose target is the engine's own offer."""
        selector = entry.target
        if selector is None:
            return None
        namespace = self.namespace
        chosen = selector.fn(namespace)
        picked = (
            (chosen[0] if chosen else None) if selector.kind is Kind.GROUP else chosen
        )
        namespace.target.bind(picked)
        return picked

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None:
        """The turn loop's question (`engine/turn.py`'s `Policy`).

        Each entry whose `if:` passes walks first when its `move:` finds a
        walk, then takes its action on the offer its `target:` picks. A list
        with no `move:` stands up from Prone before anything else, when it is
        offered, and closes on its nearest enemy when no entry is taken
        (`docs/questions.md` #29).
        """
        namespace = self.namespace
        if actor is not self._actor():
            raise EngineAssemblyError(
                f"{actor.name} was asked through an APL bound to another creature"
            )
        if self._default_move is not None:
            stand = next((offer for offer in offers if offer.ID == StandUp.ID), None)
            if stand is not None:
                return stand
        for entry in self._compiled:
            if entry.reads_target:
                _aim(entry, namespace, offers)
            if not entry.condition(namespace):
                continue
            if entry.move is not None:
                walk = _walk(entry.move, namespace, actor)
                if walk is not None:
                    return walk
            command = _pick(entry, namespace, actor, offers)
            if command is not None:
                return command
        if self._default_move is not None:
            return _walk(self._default_move, namespace, actor)
        return None

    def answer(
        self, gate_id: str, source: HookSource, ctx: Context
    ) -> Mapping[str, Any] | None:
        """The dispatcher's question (`hooks/dispatch.py`'s `Gate`): may a
        gated handler act? The first entry under `gate_id` whose `if:` passes
        answers with its `with:` parameters, evaluated now; `None` when none
        does. Unmentioned is OFF. A movement offer binds
        `trigger.mover`, `trigger.origin`, `trigger.destination` and `target`
        to the mover first; during an attack, `target` is the other party,
        the attacker for an observer, and `trigger.*` holds the attacker's
        newer offer; in any other event of another creature's, `target` is
        that creature (`docs/decisions.md` § w2e, § w3w)."""
        entries = self._under_gate.get(gate_id)
        if entries is None:
            return None
        namespace = self._namespace
        owner = self._owner
        if namespace is None or owner is None:
            namespace = self.namespace
            owner = self._actor()
        attacker = getattr(ctx, "attacker", None)
        if attacker is owner:
            # The owner's own attack, the commonest ask, answered without
            # `_face()`'s call (`docs/decisions.md` § w2i2).
            defender = ctx.defender  # type: ignore[attr-defined]
            namespace.target.creature = (
                defender
                if isinstance(defender, Creature)
                else namespace.world.holder(defender)
            )
        elif attacker is not None:
            _face(namespace, owner, attacker, ctx.defender)  # type: ignore[attr-defined]
        elif isinstance(ctx, LeaveReachContext):
            mover = namespace.world.holder(ctx.mover)
            if mover is not None:
                namespace.trigger.offer_movement(mover, ctx.origin, ctx.destination)
                namespace.target.bind(mover)
        else:
            # What another creature does, observed: `target` is that creature.
            other = next(
                (
                    each
                    for name in ("mover", "creature", "caster", "defender")
                    if (each := getattr(ctx, name, None)) is not None
                ),
                None,
            )
            if other is not None and other is not owner:
                namespace.target.bind(namespace.world.holder(other))
        for entry in entries:
            if entry.condition(namespace):
                return _choices(entry, namespace) if entry.params else NO_CHOICES
        return None

    def named(self, gate_id: str) -> frozenset[str]:
        """The options the entries answered under `gate_id` name, the Damage
        option for an entry that names none."""
        return frozenset(
            _option_of(entry) for entry in self._under_gate.get(gate_id, ())
        )

    def option(self, gate_id: str, offered: frozenset[str]) -> str | None:
        """Which of `offered` a gated handler that `answer()` has just let act
        takes: the option of the first entry under `gate_id` that is offered
        and whose `if:` passes, over the roots `answer()` bound."""
        namespace = self.namespace
        for entry in self._under_gate.get(gate_id, ()):
            option = _option_of(entry)
            if option in offered and entry.condition(namespace):
                return option
        return None


def _choices(entry: CompiledEntry, namespace: Namespace) -> dict[str, Any]:
    """The value of each of `entry`'s `with:` parameters now, by name."""
    return {name: param.fn(namespace) for name, param in entry.params}


def _option_of(entry: CompiledEntry) -> str:
    return OPPORTUNITY_OPTIONS[0] if entry.option is None else entry.option


def _face(
    namespace: Namespace, owner: Creature, attacker: Combatant, defender: Combatant
) -> None:
    """Bind `target` to the other party of an attack `owner` did not make as
    itself, and give a defender's root the attacker's offer when it is the
    newer one."""
    world = namespace.world
    striker = attacker if isinstance(attacker, Creature) else world.holder(attacker)
    if striker is owner:
        namespace.target.bind(world.holder(defender))
        return
    namespace.target.bind(striker)
    theirs = None if striker is None else _ROOTS.get(striker)
    mine = namespace.trigger
    if theirs is not None and theirs.stamp > mine.stamp:
        mine.take(theirs)


def unprovided(apl: Apl, provided: Iterable[str]) -> frozenset[str]:
    """The action ids `apl` names that neither a Command nor `provided`
    gives; the reserved `best_scored` is never one (DESIGN.md § Failing
    loudly)."""
    known = COMMAND_IDS | {BEST_SCORED} | frozenset(provided)
    return frozenset(entry.action for entry in apl.entries if entry.action not in known)


def _compile_entry(
    entry: Entry,
    schema: NamespaceSchema,
    vocabulary: frozenset[str],
    gates: Mapping[str, str],
    declared: Iterable[Param],
) -> CompiledEntry:
    action = entry.action
    if action not in vocabulary:
        close = difflib.get_close_matches(action, sorted(vocabulary), n=1)
        hint = f"; did you mean {close[0]!r}?" if close else ""
        raise AplLoadError(f"unknown APL action {action!r}{hint}")
    condition = None if entry.if_ is None else compile_condition(entry.if_, schema)
    target = None if entry.target is None else compile_selector(entry.target, schema)
    move = None if entry.move is None else compile_move(entry.move, schema)
    names = [name for name, _ in entry.with_]
    if len(set(names)) != len(names):
        raise AplLoadError(f"APL entry {action!r} names a with: param twice: {names}")
    declared = tuple(declared)
    # A name the action's features declare is theirs, not the engine's.
    theirs = {param.name for param in declared}
    engines = {name: text for name, text in entry.with_ if name not in theirs}
    weapon = engines.get(WEAPON_PARAM)
    if weapon is not None and action not in _ARMED:
        raise AplLoadError(
            f"APL entry {action!r} names a weapon; only {sorted(_ARMED)} take one"
        )
    option = engines.get(OPTION_PARAM)
    if option is not None:
        if action != OpportunityAttack.ID:
            raise AplLoadError(
                f"APL entry {action!r} names an option; only "
                f"{OpportunityAttack.ID!r} takes one"
            )
        if option not in OPPORTUNITY_OPTIONS:
            close = difflib.get_close_matches(option, OPPORTUNITY_OPTIONS, n=1)
            hint = f"; did you mean {close[0]!r}?" if close else ""
            raise AplLoadError(f"unknown opportunity attack option {option!r}{hint}")
    params = compile_with(
        action,
        declared,
        {
            name: text
            for name, text in entry.with_
            if name in theirs or name not in (WEAPON_PARAM, OPTION_PARAM)
        },
        schema,
    )
    return CompiledEntry(
        action=action,
        condition=_always if condition is None else condition.fn,
        if_=condition,
        target=target,
        move=move,
        gate=gates.get(action, action),
        params=params,
        reads_target=condition is not None
        and any(path.startswith("target.") for path in condition.reads),
        weapon=weapon,
        option=option,
    )


def _candidates(chosen: Any, kind: Kind) -> tuple[Creature, ...]:
    if kind is Kind.GROUP:
        return tuple(chosen)
    return () if chosen is None else (chosen,)


def _walk(clause: MoveClause, namespace: Namespace, actor: Creature) -> Walk | None:
    """The first legal walk the clause's selector gives, or `None`."""
    selector = clause.selector
    if clause.mode is MoveMode.HOLD or selector is None:
        return None
    world = namespace.world
    for creature in _candidates(selector.fn(namespace), selector.kind):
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
            walk = Move(actor, creature, world=world)
        else:
            walk = Retreat(actor, creature, world=world, keep_ft=_keep(clause, actor))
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


def _target_of(command: Action[Any]) -> Creature | None:
    if isinstance(
        command,
        Attack
        | Stabilize
        | Walk
        | Grapple
        | ShoveDown
        | ShovePush
        | EscapeGrapple
        | ReleaseGrapple,
    ):
        return command.target
    return None


def _matching(
    entry: CompiledEntry, actor: Creature, offers: Sequence[Action[Any]]
) -> list[Action[Any]]:
    """The offers of `entry`'s action, with the weapon it names; an `attack`
    that names none is made with what `actor` holds, its main hand first."""
    matching = [offer for offer in offers if entry.action == offer.ID]
    named = entry.weapon
    if named is None and entry.action == Attack.ID:
        held = actor.held
        if not held:
            return []
        named = held[0].name
    if named is None:
        return matching
    found: list[Action[Any]] = []
    for offer in matching:
        if isinstance(offer, Attack):
            weapon = actor.weapon if offer.weapon is None else offer.weapon
            if weapon is not None and weapon.name == named:
                found.append(offer)
    return found


def _aim(
    entry: CompiledEntry, namespace: Namespace, offers: Sequence[Action[Any]]
) -> None:
    """Bind `target` to the creature `entry` would take its action on, before
    its `if:` reads it: the first of its `target:` picks that an offer is
    against, else its first pick; with no `target:`, the nearest offer's."""
    matching = _matching(entry, namespace.self.creature, offers)
    picked: Creature | None = None
    selector = entry.target
    if selector is not None:
        candidates = _candidates(selector.fn(namespace), selector.kind)
        offered = {id(_target_of(offer)) for offer in matching}
        picked = next(
            (creature for creature in candidates if id(creature) in offered),
            candidates[0] if candidates else None,
        )
    elif matching:
        actor = namespace.self.creature
        picked = _target_of(
            min(matching, key=lambda offer: _distance(actor, _target_of(offer)))
        )
    namespace.target.bind(picked)


def _pick(
    entry: CompiledEntry,
    namespace: Namespace,
    actor: Creature,
    offers: Sequence[Action[Any]],
) -> Action[Any] | None:
    """The offer of `entry`'s action its `target:` picks, binding `target`."""
    matching = _matching(entry, actor, offers)
    if not matching:
        return None
    selector = entry.target
    chosen: Action[Any] | None = None
    if selector is None:
        chosen = min(matching, key=lambda offer: _distance(actor, _target_of(offer)))
    else:
        for creature in _candidates(selector.fn(namespace), selector.kind):
            chosen = next((o for o in matching if _target_of(o) is creature), None)
            if chosen is not None:
                break
    if chosen is not None:
        namespace.target.bind(_target_of(chosen))
        if entry.params:
            chosen.choices = _choices(entry, namespace)
        if isinstance(chosen, Attack) and chosen.trigger is None:
            # The attack rebinds this root, so a gated rider reads this attack.
            chosen.trigger = namespace.trigger
    return chosen


_ROOTS: "WeakKeyDictionary[Creature, TriggerProxy]" = WeakKeyDictionary()
"""Each creature's `trigger.*` root, from the last `bind()` of an APL to it."""


def _distance(actor: Creature, target: Creature | None) -> int:
    """How far an offer's target is; an untargeted offer counts as 0, so the
    first one offered is taken."""
    if target is None:
        return 0
    return distance_ft(
        actor.position,
        target.position,
        origin_size=actor.size,
        destination_size=target.size,
    )
