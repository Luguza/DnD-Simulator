"""The 39 Parameter Objects the 60 hooks hand to a handler, the contributions
and ledgers a handler appends to, and the participant protocols they carry.

Every context is attribute-locked: assigning a field raises `AttributeError`,
and a feature changes an event only through a mutator. A mutator raises
`PhaseError` after `close()` or with no source stamped, and every contribution
is attributed to the stamped source. `reopen()` rebinds a pooled context to a
new event. `docs/decisions.md` § w0f has the design, § w0i the pooling.
"""

import dataclasses
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import (
    Any,
    ClassVar,
    Final,
    NamedTuple,
    NoReturn,
    Protocol,
    TypeAlias,
    TypeVar,
    dataclass_transform,
)

from dndsim.core.dice import AS_ROLLED, PARSED, Dice, DiceRules
from dndsim.core.errors import EngineAssemblyError, FeatureContractError, PhaseError
from dndsim.core.geometry import Cell as Square
from dndsim.core.rng import Rng
from dndsim.core.timeline import InitiativeKey, TimeKey
from dndsim.hooks.registry import Phase
from dndsim.rules.constants import NATURAL_ONE, NATURAL_TWENTY
from dndsim.rules.enums import (
    Ability,
    ActionCost,
    ActionKind,
    Condition,
    CreatureType,
    DamageShare,
    DamageType,
    Mastery,
    Outcome,
    Sense,
    Size,
    WeaponProperty,
)

__all__ = [
    "NO_BYPASS",
    "UNNAMED",
    "WEAPON_SOURCE",
    "AbilityCheckContext",
    "ActionContext",
    "AdvantageLedger",
    "Against",
    "Amount",
    "AttackDeclaredContext",
    "AttackResolvedContext",
    "AttackRoll",
    "AttackRollContext",
    "Bypass",
    "CastSpellContext",
    "Cell",
    "CheckResolvedContext",
    "Combatant",
    "ConcentrationCheckContext",
    "ConcentrationContext",
    "ConditionContext",
    "Context",
    "CreatureTestContext",
    "D20ResolvedContext",
    "D20Roll",
    "D20TestContext",
    "DamageBag",
    "DamageDie",
    "DamagePart",
    "DamageRollContext",
    "DamageRolledContext",
    "DamageTakenContext",
    "DamageThrow",
    "DealDamage",
    "DeathSaveContext",
    "Effect",
    "EffectContext",
    "EncounterContext",
    "EnterRadiusContext",
    "Favour",
    "FollowUp",
    "ForceSave",
    "ForcedSaveContext",
    "GiveEffect",
    "GiveTempHp",
    "Heading",
    "Heal",
    "HealContext",
    "HealingBag",
    "HitContext",
    "IncomingDamageContext",
    "InitiativeContext",
    "Kill",
    "KillContext",
    "LeaveReachContext",
    "MakeAttack",
    "MakeOpportunityAttack",
    "MasteryLedger",
    "MissContext",
    "MitigationLedger",
    "Modifier",
    "ModifierBag",
    "MoveContext",
    "MoveUpTo",
    "OverrideLedger",
    "Pull",
    "Push",
    "ReducedToZeroContext",
    "Reduction",
    "Referee",
    "ResourceSpentContext",
    "RestContext",
    "RoundContext",
    "SaveResolvedContext",
    "SavingThrowContext",
    "Spell",
    "SpellDamageRollContext",
    "SpellDamageRolledContext",
    "StabilizeContext",
    "StraightToward",
    "Teleport",
    "TempHpContext",
    "TurnContext",
    "Ward",
    "Weapon",
]


# --- What a context carries ------------------------------------------------
# Members are read-only properties so that a frozen dataclass satisfies them.


class Combatant(Protocol):
    """A creature as a handler may ask about it: what it is, its hit points,
    where it stands, and how it stands to another creature.

    `hp` excludes `temp_hp` and `ward_hp`: Bloodied reads `hp` alone, and the
    three together are the pool a hit is spent against (`docs/decisions.md`
    § w1a, § w3s). Every member
    answers for a creature in no encounter: it has no allies, no enemies and
    nobody near it, and nothing blocks its sight (`docs/decisions.md` § w3p).
    """

    @property
    def name(self) -> str: ...

    @property
    def initiative(self) -> InitiativeKey: ...

    @property
    def hp(self) -> int: ...

    @property
    def max_hp(self) -> int: ...

    @property
    def temp_hp(self) -> int: ...

    @property
    def ward_hp(self) -> int:
        """What is left in the pools that absorb damage for it."""
        ...

    @property
    def size(self) -> Size: ...

    @property
    def creature_type(self) -> CreatureType: ...

    @property
    def armour_class(self) -> int: ...

    @property
    def level(self) -> int: ...

    @property
    def conditions(self) -> frozenset[Condition]:
        """Every condition it has, the ones another condition brings included:
        a Paralyzed creature has Incapacitated too."""
        ...

    def has_condition(self, condition: Condition) -> bool:
        """Whether `condition` is one of `conditions`."""
        ...

    @property
    def has_taken_turn(self) -> bool:
        """Whether a turn of its has begun in this encounter."""
        ...

    @property
    def position(self) -> Square: ...

    def distance_to(self, other: "Combatant") -> int:
        """Feet between the two creatures' spaces."""
        ...

    def within(self, distance_ft: int) -> "tuple[Combatant, ...]":
        """Every other living creature in its encounter within `distance_ft`
        of it, on any side, in seating order."""
        ...

    def is_ally_of(self, other: "Combatant") -> bool:
        """Whether the two are different creatures on one side."""
        ...

    def is_enemy_of(self, other: "Combatant") -> bool:
        """Whether the two are on different sides."""
        ...

    def can_see(self, other: "Combatant") -> bool:
        """Whether it can see `other`. A creature can always see itself."""
        ...


class Weapon(Protocol):
    """The weapon an attack is made with: its damage, mastery, reach, range,
    whether it is a Ranged weapon, whether it is held in two hands, and `has()`
    for one weapon property.

    `damage` is a die, or an `int` for a flat amount with no die
    (`docs/decisions.md` § w1f, § w2f2)."""

    @property
    def name(self) -> str: ...

    @property
    def damage(self) -> Dice | int: ...

    @property
    def damage_type(self) -> DamageType: ...

    @property
    def mastery(self) -> Mastery | None: ...

    @property
    def reach_ft(self) -> int: ...

    @property
    def range_ft(self) -> tuple[int, int] | None: ...

    @property
    def ranged(self) -> bool: ...

    @property
    def two_handed(self) -> bool: ...

    def has(self, prop: WeaponProperty) -> bool: ...


class Spell(Protocol):
    """A spell being cast or concentrated on."""

    @property
    def name(self) -> str: ...

    @property
    def level(self) -> int: ...


@dataclass(frozen=True, slots=True)
class Against:
    """What a saving throw or an ability check is against: the `effect` that
    calls for it, by its id; every condition succeeding avoids or ends; and
    the spell, when it is a spell's (`docs/decisions.md` § w3q)."""

    effect: str | None = None
    conditions: frozenset[Condition] = frozenset()
    spell: Spell | None = None


UNNAMED: Final = Against()
"""A save or a check that names nothing it is against."""


class Effect(Protocol):
    """An effect on its way onto a creature: its name, the creature that made
    it, the conditions it is, and whether it requires its target to be seen."""

    REQUIRES_SIGHT: ClassVar[bool]
    CONDITIONS: ClassVar[frozenset[Condition]]

    @property
    def name(self) -> str: ...

    @property
    def caster(self) -> Combatant | None: ...


class Ward(Protocol):
    """A pool that absorbs damage: `absorb()` takes up to `amount` out of it
    and returns how much it took. `absorbs` is whether it is such a pool."""

    @property
    def absorbs(self) -> bool: ...

    def absorb(self, amount: int) -> int: ...


class Cell(Protocol):
    """One 5-foot square of the grid."""

    @property
    def x(self) -> int: ...

    @property
    def y(self) -> int: ...


# --- What a feature contributes --------------------------------------------


class DamagePart(NamedTuple):
    """One contribution to a damage roll, attributed to whoever made it.

    **`dice` double on a critical hit and `flat` never does** (DESIGN.md
    § Structural prevention over testing), unless `doubles` is off.
    `damage_type=None` means the type of the attack this rides on
    (`docs/decisions.md` § w0f). `times` multiplies what the part comes to,
    dice and flat.
    """

    dice: Dice | None
    flat: int
    damage_type: DamageType | None
    source: str
    doubles: bool = True
    times: int = 1

    def on_crit(self) -> "DamagePart":
        """This contribution as it lands on a critical hit: dice doubled."""
        dice = self.dice
        if dice is None or not self.doubles:
            return self
        return self._replace(dice=dice.doubled())

    def __str__(self) -> str:
        return f"{_amount(self.dice, self.flat)} [{self.source}]"


_new_part: Final = tuple.__new__


class Modifier(NamedTuple):
    """A contribution whose dice do **not** double: a bonus to a D20 Test,
    healing, temporary hit points, a bump to a save DC or to AC
    (`docs/decisions.md` § w0f)."""

    dice: Dice | None
    flat: int
    source: str

    def __str__(self) -> str:
        return f"{_amount(self.dice, self.flat)} [{self.source}]"


class Reduction(NamedTuple):
    """A reduction of incoming damage, of `types` alone or, with `None`, of
    whatever it deals. Its dice do not double."""

    dice: Dice | None
    flat: int
    source: str
    types: frozenset[DamageType] | None = None

    def __str__(self) -> str:
        return f"{_amount(self.dice, self.flat)} [{self.source}]"


@dataclass(frozen=True, slots=True)
class Bypass:
    """The damage types whose Resistance, and whose Immunity, an instance of
    damage ignores."""

    resistance: frozenset[DamageType] = frozenset()
    immunity: frozenset[DamageType] = frozenset()


NO_BYPASS: Final = Bypass()
"""Damage that ignores no defence."""

WEAPON_SOURCE: Final = "engine.attack"
"""The source of the weapon's own damage in an attack's bag."""


def _amount(dice: Dice | None, flat: int) -> str:
    if dice is None:
        return f"{flat:+d}"
    return str(dice) if flat == 0 else f"{dice}{flat:+d}"


# --- What a handler can start -----------------------------------------------
# Each names what is to happen once the event is over (`docs/decisions.md`
# § w3t). `by` is who does it, or `None` for nobody.


@dataclass(frozen=True, slots=True, init=False)
class Amount:
    """Dice and a flat number, rolled when the follow-up happens."""

    dice: Dice | None
    flat: int

    def __init__(self, dice: str | Dice | None = None, flat: int = 0) -> None:
        if dice is None and flat == 0:
            raise ValueError("an amount needs dice, flat, or both")
        object.__setattr__(self, "dice", _as_dice(dice))
        object.__setattr__(self, "flat", flat)

    def roll(self, rng: Rng) -> int:
        """What it comes to, its dice thrown now."""
        return self.flat if self.dice is None else self.dice.roll(rng) + self.flat


@dataclass(frozen=True, slots=True)
class DealDamage:
    """`target` takes damage of its own, apart from the event's. A Critical
    Hit does not double it."""

    target: Combatant
    amount: Amount
    damage_type: DamageType
    by: Combatant | None
    bypass: Bypass = NO_BYPASS


@dataclass(frozen=True, slots=True)
class Heal:
    """`target` regains hit points."""

    target: Combatant
    amount: Amount
    by: Combatant | None


@dataclass(frozen=True, slots=True)
class GiveTempHp:
    """`target` gains temporary hit points, if that is more than it has."""

    target: Combatant
    amount: Amount


@dataclass(frozen=True, slots=True)
class GiveEffect:
    """`target` gains `effect`, as `ctx.apply_effect()` gives one: for what a
    saving throw decides."""

    target: Combatant
    effect: Effect


@dataclass(frozen=True, slots=True)
class Push:
    """`target` is moved up to `distance_ft` directly away from `away_from`,
    as far as nobody stands in the way."""

    target: Combatant
    away_from: Combatant
    distance_ft: int


@dataclass(frozen=True, slots=True)
class Pull:
    """`target` is moved up to `distance_ft` directly toward `toward`, as far
    as nobody stands in the way."""

    target: Combatant
    toward: Combatant
    distance_ft: int


@dataclass(frozen=True, slots=True)
class Teleport:
    """`target` disappears and appears on `square`, if nobody stands there."""

    target: Combatant
    square: Cell


@dataclass(frozen=True, slots=True)
class MakeAttack:
    """`attacker` makes one attack against `target` with `weapon`, or with what
    is in its main hand, if it still can."""

    attacker: Combatant
    target: Combatant
    weapon: Weapon | None = None


@dataclass(frozen=True, slots=True)
class MakeOpportunityAttack:
    """`attacker` makes an Opportunity Attack against `target`, which has not
    left its reach, if its policy makes one now and it has the Reaction for it.

    Whether `attacker` sees `target`, and how near it is beyond the reach of the
    attack itself, is for the handler to ask."""

    attacker: Combatant
    target: Combatant


class Heading(Protocol):
    """Where the policy sends a granted walk: what a `with:` parameter that
    `moves` comes to, for a handler to hand on."""

    @property
    def source(self) -> str:
        """The `move:` clause it was written as."""


@dataclass(frozen=True, slots=True)
class StraightToward:
    """A granted walk directly toward `target`, until it is in reach."""

    target: Combatant


@dataclass(frozen=True, slots=True)
class MoveUpTo:
    """`mover` walks up to `distance_ft` at once, on anybody's turn, out of
    none of its turn's movement. `to` is the way it takes, `None` to stay.

    It provokes nobody, or, with `spared`, everybody but those. With
    `reaction` it costs `mover` its Reaction, and does nothing without one.
    """

    mover: Combatant
    distance_ft: int
    to: Heading | StraightToward | None
    spared: tuple[Combatant, ...] | None = None
    reaction: bool = False


@dataclass(frozen=True, slots=True)
class Kill:
    """`target` dies, whatever its hit points."""

    target: Combatant


def _nothing(target: Combatant) -> "tuple[FollowUp, ...]":
    return ()


@dataclass(frozen=True, slots=True)
class ForceSave:
    """Each of `targets` makes a saving throw, and what its own result does
    follows: `on_failure` and `on_success` are asked with the creature that
    saved. `damaging` is whether either deals damage, and raises
    `FeatureContractError` when one does that did not say so."""

    targets: tuple[Combatant, ...]
    ability: Ability
    dc: int
    by: Combatant | None
    against: Against = UNNAMED
    on_failure: "Callable[[Combatant], Sequence[FollowUp]]" = _nothing
    on_success: "Callable[[Combatant], Sequence[FollowUp]]" = _nothing
    damaging: bool = False


FollowUp: TypeAlias = (
    DealDamage
    | Heal
    | GiveTempHp
    | GiveEffect
    | Push
    | Pull
    | Teleport
    | MakeAttack
    | MakeOpportunityAttack
    | MoveUpTo
    | Kill
    | ForceSave
)
"""Everything a handler can ask the engine to do once the event is over."""


NO_CHOICES: Final[Mapping[str, Any]] = MappingProxyType({})
"""What a policy entry with no `with:` parameters chose."""


class Referee(Protocol):
    """The encounter, as a handler asks it for something."""

    def ask(self, source: str, request: FollowUp) -> None: ...

    def roll(self, source: str, dice: Dice) -> int: ...

    def save(
        self,
        source: str,
        creature: Combatant,
        ability: Ability,
        *,
        dc: int,
        by: Combatant | None,
        against: Against,
    ) -> bool:
        """Have `creature` make a saving throw now, and return whether it
        succeeded."""
        ...

    def may_act(self, creature: Combatant, action: str, cost: ActionCost) -> bool:
        """Whether `creature` may spend `cost` on `action`, which a handler of
        its own is about to take."""
        ...

    def acted(self, creature: Combatant, action: str, cost: ActionCost) -> None:
        """Announce that a handler of `creature`'s own took `action`."""
        ...


# --- The mutable collections a feature appends to ---------------------------


class _Bag:
    """Shared machinery for the append-only collections hung off a context.

    A bag holds its context's frame, from which every mutation reads whether
    the context is live and which source to attribute it to.

    `_touched` is whether anything was put in it since it was last emptied by
    `reopen()`, which leaves alone one that was not. Every mutator sets it by
    asking `_acting_source()`; one that does not ask, or an engine-side write,
    has to set it itself (`docs/decisions.md` § w3x).
    """

    __slots__ = ("_frame", "_touched")

    TRAVELS: ClassVar[bool] = False
    """Whether later contexts are handed this bag, so that the context which
    owns it has to bind it again on `reopen()`."""

    def __init__(self) -> None:
        self._frame: _Frame | None = None
        self._touched = False

    def _bind(self, frame: "_Frame") -> None:
        """Attach this bag to its context's frame. The context does this once."""
        self._frame = frame

    def _acting_source(self, action: str) -> str:
        """Who is acting, or a `PhaseError` saying why nobody is.

        The two `add()` methods inline the happy path of this
        (`docs/decisions.md` § w0i); a change
        to the checks here belongs there too.
        """
        frame = self._frame
        if frame is None:
            raise PhaseError(
                f"{action} on a bag that belongs to no context. Bags are fields "
                "of a context and are bound when it is constructed; a loose one "
                "has no event to contribute to."
            )
        self._touched = True
        return _acting_source(frame, action)

    def clear(self) -> None:
        raise NotImplementedError


class _DiceBag(_Bag):
    """A bag whose dice a handler can say how to read, before they are thrown.
    Each rule holds for every die in the bag, whoever added it and whenever."""

    __slots__ = ()

    _rules: DiceRules

    def floor_dice(self, face: int) -> None:
        """Treat every die below `face` as `face`: "treat any 1 or 2 on a
        damage die as a 3" is `floor_dice(3)`."""
        source = self._acting_source("floor_dice()")
        if face < 2:
            raise ValueError(f"{source} raised dice to {face}, which raises none")
        self._rule(replace(self._rules, floor=max(self._rules.floor, face)))

    def reroll_dice(self, face: int) -> None:
        """Roll every die that shows `face` or less again, once, and use the
        new roll: "reroll the die if it rolls a 1" is `reroll_dice(1)`."""
        source = self._acting_source("reroll_dice()")
        if face < 1:
            raise ValueError(f"{source} rerolled dice of {face}, which none shows")
        self._rule(replace(self._rules, reroll=max(self._rules.reroll, face)))

    def maximise_dice(self) -> None:
        """Use the highest number of every die instead of rolling it."""
        self._acting_source("maximise_dice()")
        self._rule(replace(self._rules, maximised=True))

    def _rule(self, rules: DiceRules) -> None:
        raise NotImplementedError


class DamageBag(_DiceBag):
    """The damage an event has accumulated so far. `ctx.damage.add(...)`.

    A feature contributes a part, reads the whole, and changes what is there.
    Nothing here rolls or totals the dice.
    """

    __slots__ = ("_altered", "_bypass", "_factor", "_parts", "_rules", "_type")

    def __init__(self, damage_type: DamageType | None = None) -> None:
        _Bag.__init__(self)
        self._parts: list[DamagePart] = []
        self._type = damage_type
        self._rules = AS_ROLLED
        self._bypass = NO_BYPASS
        self._factor = 1
        # Whether anything but `add()` and `retype()` of the whole was called:
        # few attacks' damage is, and this is cleared and asked once an attack
        # (`docs/decisions.md` § w3s).
        self._altered = False

    def add(
        self,
        *,
        dice: str | Dice | None = None,
        flat: int = 0,
        damage_type: DamageType | None = None,
        doubles: bool = True,
    ) -> DamagePart:
        """Contribute damage. `dice` doubles on a crit; `flat` never does.

        `damage_type=None` inherits the type of the attack this rides on.
        `doubles=False` is for a die the rules add to a Critical Hit's own
        ("roll one additional damage die"). Raises `ValueError` when both
        `dice` and `flat` are empty.
        """
        frame = self._frame
        if frame is None or frame.source is None or not frame.open:
            source = self._acting_source("ctx.damage.add()")
        else:
            source = frame.source
        if dice is not None and not isinstance(dice, Dice):
            dice = PARSED.get(dice) or Dice.parse(dice)
        elif dice is None and flat == 0:
            raise ValueError(
                f"{source} added no damage: pass dice, flat, or both. An empty "
                "contribution is a feature that meant to return SKIPPED."
            )
        # `DamagePart(...)` without the Python call a `NamedTuple`'s `__new__`
        # is: the hot path builds one per contribution (`docs/decisions.md`
        # § w3x).
        part = _new_part(DamagePart, (dice, flat, damage_type, source, doubles, 1))
        self._parts.append(part)
        self._touched = True
        if not doubles:
            self._altered = True
        return part

    def retype(self, damage_type: DamageType, part: DamagePart | None = None) -> None:
        """Make the attack deal `damage_type` instead of its own, every part
        that inherits its type included, or `part` alone deal it."""
        self._acting_source("ctx.damage.retype()")
        if part is None:
            self._type = damage_type
        else:
            self._swap(part, part._replace(damage_type=damage_type))

    def replace(
        self, part: DamagePart, *, dice: str | Dice | None = None, flat: int = 0
    ) -> DamagePart:
        """Put `dice` + `flat` in the place of what `part` deals, and return
        the part that now stands there, still under its own source."""
        source = self._acting_source("ctx.damage.replace()")
        rolled = _as_dice(dice)
        if rolled is None and flat == 0:
            raise ValueError(f"{source} replaced damage with none")
        return self._swap(part, part._replace(dice=rolled, flat=flat))

    def multiply(self, factor: int, part: DamagePart | None = None) -> None:
        """Multiply the whole damage by `factor`, what is added later
        included, or `part` alone."""
        source = self._acting_source("ctx.damage.multiply()")
        if factor < 2:
            raise ValueError(
                f"{source} multiplied damage by {factor}; what makes it less is "
                "ctx.halve() or ctx.reduce(), on its way in"
            )
        if part is None:
            self._factor *= factor
            self._altered = True
        else:
            self._swap(part, part._replace(times=part.times * factor))

    def ignore_resistance(self, *damage_types: DamageType) -> None:
        """Let this damage ignore Resistance to `damage_types`."""
        self._acting_source("ctx.damage.ignore_resistance()")
        held = self._bypass
        self._bypass = replace(held, resistance=held.resistance.union(damage_types))
        self._altered = True

    def ignore_immunity(self, *damage_types: DamageType) -> None:
        """Let this damage ignore Immunity to `damage_types`. Resistance is
        `ignore_resistance()`'s."""
        self._acting_source("ctx.damage.ignore_immunity()")
        held = self._bypass
        self._bypass = replace(held, immunity=held.immunity.union(damage_types))
        self._altered = True

    def _rule(self, rules: DiceRules) -> None:
        self._rules = rules
        self._altered = True

    def _swap(self, part: DamagePart, other: DamagePart) -> DamagePart:
        for index, each in enumerate(self._parts):
            # Two parts can be equal, so it is this one or none.
            if each is part:
                self._parts[index] = other
                self._altered = True
                return other
        raise ValueError(
            f"{part} is not in this damage: read the part off ctx.damage in "
            "the handler that changes it, since another may have changed it"
        )

    def throw(self, rng: Rng, *, critical: bool) -> "DamageThrow":
        """Roll it, every part's dice in the order it was added."""
        return DamageThrow(self, rng, critical=critical)

    @property
    def parts(self) -> tuple[DamagePart, ...]:
        """Every contribution, in the order it was made."""
        return tuple(self._parts)

    @property
    def weapon(self) -> DamagePart | None:
        """The weapon's own damage, or `None` on a miss: its dice with the
        ability modifier, or the flat damage of a weapon with no die, whose
        modifier is a part of its own."""
        return _weapon_part(self._parts)

    @property
    def types(self) -> frozenset[DamageType]:
        """Every damage type here, as it now stands."""
        return frozenset(self._type_of(part) for part in self._parts)

    @property
    def bypass(self) -> Bypass:
        """The defences this damage ignores."""
        return self._bypass

    def _type_of(self, part: DamagePart) -> DamageType:
        damage_type = part.damage_type or self._type
        if damage_type is None:
            raise EngineAssemblyError(
                f"{part} inherits the type of the damage it rides on, and this "
                "bag was given none"
            )
        return damage_type

    def clear(self) -> None:
        self._parts.clear()
        self._type = None
        if self._altered:
            self._rules = AS_ROLLED
            self._bypass = NO_BYPASS
            self._factor = 1
            self._altered = False

    def __iter__(self) -> Iterator[DamagePart]:
        return iter(self._parts)

    def __len__(self) -> int:
        return len(self._parts)

    def __repr__(self) -> str:
        return f"DamageBag({', '.join(str(p) for p in self._parts)})"


def _weapon_part(parts: Sequence[DamagePart]) -> DamagePart | None:
    # The engine adds it first; a weapon with no die has its modifier second.
    if parts and parts[0].source == WEAPON_SOURCE:
        return parts[0]
    return None


class DamageDie(NamedTuple):
    """One die of a damage roll: the part it belongs to, its sides, the face
    it counts as, and its place in the throw."""

    part: DamagePart
    sides: int
    face: int
    place: tuple[int, int]


class DamageThrow(_Bag):
    """A `DamageBag` rolled: the dice on the table, before any defence.

    A handler rerolls through it, and the next one reads the dice as they now
    are. The dice come from the encounter's own generator, never from the
    handler, and the bag's rules for its dice hold for a reroll too.
    """

    __slots__ = ("_bag", "_faces", "_parts", "_rng")

    def __init__(self, bag: DamageBag, rng: Rng, *, critical: bool) -> None:
        _Bag.__init__(self)
        self._bag = bag
        self._rng = rng
        self._parts = bag.parts
        self._faces: list[list[int]] = []
        for part in self._parts:
            dice = part.on_crit().dice if critical else part.dice
            self._faces.append([] if dice is None else dice.throw(rng, bag._rules))

    def reroll(self, die: DamageDie) -> int:
        """Roll one of `dice` again, and return the new face, which counts."""
        self._acting_source("ctx.thrown.reroll()")
        pool, index = die.place
        face = self._bag._rules.face(die.sides, self._rng)
        self._faces[pool][index] = face
        return face

    def roll_twice(self, part: DamagePart) -> None:
        """Roll all of one part's dice again, and keep whichever roll came to
        more."""
        source = self._acting_source("ctx.thrown.roll_twice()")
        for pool, each in enumerate(self._parts):
            if each is part and part.dice is not None:
                faces = self._faces[pool]
                sides = part.dice.sides
                again = Dice(len(faces), sides).throw(self._rng, self._bag._rules)
                self._faces[pool] = max(faces, again, key=sum)
                return
        raise ValueError(f"{source} rolled {part} twice, which has no dice here")

    @property
    def dice(self) -> tuple[DamageDie, ...]:
        """Every die, in the order thrown."""
        return tuple(
            DamageDie(part, part.dice.sides, face, (pool, index))
            for pool, part in enumerate(self._parts)
            if part.dice is not None
            for index, face in enumerate(self._faces[pool])
        )

    @property
    def weapon(self) -> DamagePart | None:
        """The weapon's own damage, as `DamageBag.weapon`."""
        return _weapon_part(self._parts)

    def came_to(self) -> tuple[tuple[DamagePart, int], ...]:
        """Each part and what it deals, multiplied out."""
        factor = self._bag._factor
        return tuple(
            (part, (sum(faces) + part.flat) * part.times * factor)
            for part, faces in zip(self._parts, self._faces, strict=True)
        )

    def amounts(self) -> dict[DamageType, int]:
        """The damage per type, in the order each type was first added."""
        amounts: dict[DamageType, int] = {}
        for part, amount in self.came_to():
            damage_type = self._bag._type_of(part)
            amounts[damage_type] = amounts.get(damage_type, 0) + amount
        return amounts


class ModifierBag(_Bag):
    """Contributions whose dice do not double: `ctx.bonus.add(flat=2)`.

    The same append-only shape as `DamageBag`, over `Modifier`.
    """

    __slots__ = ("_parts",)

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._parts: list[Modifier] = []

    def add(self, *, dice: str | Dice | None = None, flat: int = 0) -> Modifier:
        """Contribute a modifier."""
        frame = self._frame
        if frame is None or frame.source is None or not frame.open:
            source = self._acting_source("add()")
        else:
            source = frame.source
        if dice is not None and not isinstance(dice, Dice):
            dice = Dice.parse(dice)
        elif dice is None and flat == 0:
            raise ValueError(
                f"{source} added nothing: pass dice, flat, or both. An empty "
                "contribution is a feature that meant to return SKIPPED."
            )
        modifier = Modifier(dice, flat, source)
        self._parts.append(modifier)
        self._touched = True
        return modifier

    @property
    def parts(self) -> tuple[Modifier, ...]:
        """Every contribution, in the order it was made."""
        return tuple(self._parts)

    @property
    def flat_total(self) -> int:
        """The flat contributions summed. The dice are the engine's to roll."""
        return sum(m.flat for m in self._parts)

    def clear(self) -> None:
        self._parts.clear()

    def __iter__(self) -> Iterator[Modifier]:
        return iter(self._parts)

    def __len__(self) -> int:
        return len(self._parts)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({', '.join(str(m) for m in self._parts)})"


class HealingBag(_DiceBag, ModifierBag):
    """The healing an event has accumulated: a `ModifierBag` whose dice a
    handler can say how to read."""

    __slots__ = ("_rules",)

    def __init__(self) -> None:
        ModifierBag.__init__(self)
        self._rules = AS_ROLLED

    @property
    def rules(self) -> DiceRules:
        """How the dice are read, for the engine to roll them."""
        return self._rules

    def _rule(self, rules: DiceRules) -> None:
        self._rules = rules

    def clear(self) -> None:
        ModifierBag.clear(self)
        self._rules = AS_ROLLED


class AdvantageLedger(_Bag):
    """Who asked for advantage and who imposed disadvantage, by name, and what
    takes either away.

    Collections rather than a boolean; `edge()` derives the result with
    cancellation applied, so no handler's order matters (DESIGN.md
    § Structural prevention over testing; `docs/decisions.md` § w3r).
    """

    __slots__ = (
        "_advantage",
        "_disadvantage",
        "_forbids_advantage",
        "_forbids_disadvantage",
        "_ignored_advantage",
        "_ignored_disadvantage",
        "_taken_away",
    )

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._advantage: list[tuple[str, str]] = []
        self._disadvantage: list[tuple[str, str]] = []
        self._ignored_advantage: list[str] = []
        self._ignored_disadvantage: list[str] = []
        self._forbids_advantage = False
        self._forbids_disadvantage = False
        # Whether any of the four above is set. Few rolls have one, and this is
        # cleared and asked once an attack (`docs/decisions.md` § w3r).
        self._taken_away = False

    def grant(self, reason: str) -> None:
        """Record one source of advantage."""
        self._advantage.append((self._acting_source("grant_advantage()"), reason))

    def impose(self, reason: str) -> None:
        """Record one source of disadvantage."""
        self._disadvantage.append(
            (self._acting_source("impose_disadvantage()"), reason)
        )

    def forbid_advantage(self) -> None:
        self._acting_source("forbid_advantage()")
        self._forbids_advantage = self._taken_away = True

    def forbid_disadvantage(self) -> None:
        self._acting_source("forbid_disadvantage()")
        self._forbids_disadvantage = self._taken_away = True

    def ignore_advantage(self, cause: str) -> None:
        self._acting_source("ignore_advantage()")
        self._ignored_advantage.append(cause)
        self._taken_away = True

    def ignore_disadvantage(self, cause: str) -> None:
        self._acting_source("ignore_disadvantage()")
        self._ignored_disadvantage.append(cause)
        self._taken_away = True

    @property
    def advantage_sources(self) -> tuple[str, ...]:
        return tuple(f"{source}: {reason}" for source, reason in self._advantage)

    @property
    def disadvantage_sources(self) -> tuple[str, ...]:
        return tuple(f"{source}: {reason}" for source, reason in self._disadvantage)

    def edge(self, *, granted: bool = False) -> int:
        """1 when the roll is made with advantage, -1 with disadvantage, 0 with
        neither or both. `granted` counts one more source of advantage."""
        if not self._taken_away:
            return (granted or self._advantage != []) - (self._disadvantage != [])
        for_it = not self._forbids_advantage and (
            granted or _stands(self._advantage, self._ignored_advantage)
        )
        against_it = not self._forbids_disadvantage and _stands(
            self._disadvantage, self._ignored_disadvantage
        )
        return for_it - against_it

    def clear(self) -> None:
        self._advantage.clear()
        self._disadvantage.clear()
        if self._taken_away:
            self._ignored_advantage.clear()
            self._ignored_disadvantage.clear()
            self._forbids_advantage = False
            self._forbids_disadvantage = False
            self._taken_away = False

    def __repr__(self) -> str:
        return (
            f"AdvantageLedger(advantage={self.advantage_sources!r}, "
            f"disadvantage={self.disadvantage_sources!r})"
        )


def _stands(claims: list[tuple[str, str]], ignored: list[str]) -> bool:
    """Whether any claim is left once those whose source or reason is in
    `ignored` are taken out."""
    return any(
        source not in ignored and reason not in ignored for source, reason in claims
    )


class D20Roll(_Bag):
    """The d20 of one D20 Test, before it is thrown and after.

    One roll goes through every hook of its test. Before the throw a handler
    may `floor()` or `replace()` it; after it, also `reroll()` it, `add()` to
    it or `subtract()` from it, and the next handler reads the roll as it now
    is. The dice come from the encounter's own generator, never from the
    handler. Once the test's outcome is settled every mutator raises
    `PhaseError` (`docs/decisions.md` § w3r).
    """

    __slots__ = (
        "_changes",
        "_dice",
        "_edge",
        "_floor",
        "_ledger",
        "_modifier",
        "_natural",
        "_replaced",
        "_rng",
        "_settled",
        "_total",
    )

    TRAVELS: ClassVar[bool] = True

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._changes: list[str] = []
        self._ledger: AdvantageLedger | None = None
        self._modifier = 0
        self._dice: tuple[int, ...] = ()
        self._edge = 0
        self._natural = 0
        self._total = 0
        self.clear()

    def clear(self) -> None:
        self._changes.clear()
        self._rng: Rng | None = None
        self._replaced: int | None = None
        self._floor = 0
        self._settled = False

    # -- the engine's side ---------------------------------------------------

    def throw(self, rng: Rng, ledger: AdvantageLedger, modifier: int) -> None:
        """Roll the die under `ledger`'s advantage or disadvantage and add
        `modifier`. A roll already replaced rolls nothing."""
        self._touched = True
        self._rng = rng
        self._ledger = ledger
        self._modifier = modifier
        replaced = self._replaced
        if replaced is None:
            # With no claim either way there is no edge, whatever is forbidden.
            edge = 0
            if ledger._advantage or ledger._disadvantage:
                edge = ledger.edge()
            self._edge = edge
            natural = rng.roll(20)
            if edge:
                second = rng.roll(20)
                self._dice = (natural, second)
                if second > natural if edge > 0 else second < natural:
                    natural = second
            else:
                self._dice = (natural,)
        else:
            self._edge = 0
            self._dice = (replaced,)
            natural = replaced
        if natural < self._floor:
            natural = self._floor
        self._natural = natural
        self._total = natural + modifier

    def settle(self) -> None:
        """Take no more changes: the outcome has been read off the roll."""
        self._touched = True
        self._settled = True

    def _read(self) -> None:
        """Bring `natural` and `total` up to date with the dice."""
        dice = self._dice
        natural = max(dice) if self._edge > 0 else min(dice)
        if natural < self._floor:
            natural = self._floor
        self._natural = natural
        self._total = natural + self._modifier

    # -- what a feature may do -----------------------------------------------

    def reroll(self, *, advantage: bool = False) -> int:
        """Roll again, and return the new `natural`.

        Of two dice only the lower is rolled again (XPHB, "D20 Tests" ->
        Advantage/Disadvantage, on rerolls). `advantage=True` is a new roll of
        the whole test with one more source of advantage.
        """
        source, rng = self._after("ctx.roll.reroll()")
        before = self._natural
        ledger = self._ledger
        if advantage and ledger is not None:
            self._edge = ledger.edge(granted=True)
            self._dice = tuple(rng.roll(20) for _ in range(2 if self._edge else 1))
        else:
            self._dice = (*sorted(self._dice)[1:], rng.roll(20))
        self._read()
        self._changes.append(f"{source}: rerolled {before} as {self._natural}")
        return self._natural

    def replace(self, natural: int) -> None:
        """Make the roll a `natural`, whatever was or would be rolled, two
        dice included."""
        source = self._before("ctx.roll.replace()")
        if not NATURAL_ONE <= natural <= NATURAL_TWENTY:
            raise ValueError(f"{source} replaced a d20 with {natural}")
        self._changes.append(f"{source}: replaced with {natural}")
        self._replaced = natural
        if self._rng is not None:
            self._edge = 0
            self._dice = (natural,)
            self._read()

    def floor(self, natural: int) -> None:
        """Treat a d20 below `natural` as `natural`, a later reroll's too."""
        source = self._before("ctx.roll.floor()")
        self._changes.append(f"{source}: no lower than {natural}")
        self._floor = max(self._floor, natural)
        if self._rng is not None:
            self._read()

    def add(self, *, dice: str | Dice | None = None, flat: int = 0) -> int:
        """Add to the total after the throw, rolling `dice` now, and return
        what was added. Before the throw, use `ctx.bonus`."""
        return self._shift("ctx.roll.add()", dice, flat, 1)

    def subtract(self, *, dice: str | Dice | None = None, flat: int = 0) -> int:
        """Take from the total after the throw, and return what was taken. AC
        raised once an attack has hit is this too: the comparison is the
        same."""
        return self._shift("ctx.roll.subtract()", dice, flat, -1)

    def _shift(self, action: str, dice: str | Dice | None, flat: int, sign: int) -> int:
        source, rng = self._after(action)
        rolled = _as_dice(dice)
        if rolled is None and flat == 0:
            raise ValueError(f"{source} changed the roll by nothing")
        amount = flat if rolled is None else flat + rolled.roll(rng)
        self._changes.append(f"{source}: {sign * amount:+d}")
        self._modifier += sign * amount
        self._read()
        return amount

    def _before(self, action: str) -> str:
        """Who is acting, at any time until the outcome is settled."""
        source = self._acting_source(action)
        if self._settled:
            raise PhaseError(
                f"{source} called {action} on a roll whose outcome is settled: "
                "what follows from it has begun. An attack's roll is changed at "
                "on_attack_rolled, on_miss or on_hit_taken, not at on_hit."
            )
        return source

    def _after(self, action: str) -> tuple[str, Rng]:
        """Who is acting on a roll already thrown, and what it was thrown
        with."""
        source = self._before(action)
        return source, self._thrown(action)

    def _thrown(self, action: str) -> Rng:
        rng = self._rng
        if rng is None:
            raise PhaseError(
                f"{action} on a d20 that has not been rolled yet. Before the "
                "roll a handler grants advantage, adds to ctx.bonus, or calls "
                "ctx.roll.floor() or ctx.roll.replace()."
            )
        return rng

    # -- what anyone may read ------------------------------------------------

    @property
    def dice(self) -> tuple[int, ...]:
        """The faces on the table: two under advantage or disadvantage."""
        self._thrown("ctx.roll.dice")
        return self._dice

    @property
    def natural(self) -> int:
        """The d20 as it counts, floored or replaced."""
        if self._rng is None:
            self._thrown("ctx.roll.natural")
        return self._natural

    @property
    def total(self) -> int:
        """The d20 and everything added to it."""
        if self._rng is None:
            self._thrown("ctx.roll.total")
        return self._total

    @property
    def changed_by(self) -> tuple[str, ...]:
        """The source ids of whoever made each of `changes`."""
        return tuple(change.split(": ", 1)[0] for change in self._changes)

    @property
    def changes(self) -> tuple[str, ...]:
        """What handlers did to the roll, and who, in order."""
        return tuple(self._changes)

    def __repr__(self) -> str:
        if self._rng is None:
            return f"{type(self).__name__}(not rolled)"
        return f"{type(self).__name__}({self._dice} -> {self._total})"


class AttackRoll(D20Roll):
    """An attack's d20, which also says what it did once the defender's AC is
    known: `outcome` follows every change to the roll."""

    __slots__ = ("_armour_class", "_critical", "_crit_threshold", "_outcome", "_turned")

    def clear(self) -> None:
        # `D20Roll.clear()` written out: the hot path clears one an attack.
        self._changes.clear()
        self._rng = None
        self._replaced = None
        self._floor = 0
        self._settled = False
        self._armour_class: int | None = None
        self._turned: bool | None = None

    def compare(
        self, armour_class: int, *, crit_threshold: int, critical: bool
    ) -> None:
        """Hold the roll against `armour_class`. `critical` makes any hit a
        Critical Hit."""
        self._touched = True
        self._armour_class = armour_class
        self._crit_threshold = crit_threshold
        self._critical = critical
        natural = self._natural
        hits = self._turned
        if hits is None:
            hits = natural == NATURAL_TWENTY or (
                natural != NATURAL_ONE and self._total >= armour_class
            )
        if hits:
            # This decides whether a hit is a critical one. It never decides
            # whether the roll hit (`docs/decisions.md` § w1f).
            self._outcome = (
                Outcome.CRITICAL_HIT
                if critical or natural >= crit_threshold
                else Outcome.HIT
            )
        else:
            self._outcome = (
                Outcome.CRITICAL_MISS if natural == NATURAL_ONE else Outcome.MISS
            )

    def _read(self) -> None:
        super()._read()
        self._compare_again()

    def _compare_again(self) -> None:
        armour_class = self._armour_class
        if armour_class is not None:
            self.compare(
                armour_class,
                crit_threshold=self._crit_threshold,
                critical=self._critical,
            )

    def _turn(self, *, hits: bool, action: str, reason: str) -> None:
        source, _ = self._after(action)
        if self._armour_class is None:
            raise PhaseError(f"{action} on an attack not yet compared to an AC")
        self._changes.append(f"{source}: {reason}")
        self._turned = hits
        self._compare_again()

    @property
    def outcome(self) -> Outcome:
        """How the attack resolves as the roll now stands."""
        if self._armour_class is None:
            raise PhaseError(
                "ctx.roll.outcome on an attack roll not yet compared to an AC: "
                "on_attack_rolled comes first, and a handler there changes the "
                "roll without knowing whether it hits."
            )
        return self._outcome


def _as_dice(dice: str | Dice | None) -> Dice | None:
    """Accept `"2d6"` or a shared `Dice`; `Dice.parse` rejects `"1d8+3"`."""
    if dice is None or isinstance(dice, Dice):
        return dice
    return Dice.parse(dice)


# --- The lifecycle a mutator is checked against -----------------------------


class _Frame:
    """The one mutable cell in an otherwise frozen context: the provenance
    stamp, the current handler's band, whether the moment is open, the veto if
    one was cast, the encounter of the creature last dispatched to, and what
    the policy chose for the gated handler now running."""

    __slots__ = (
        "choices",
        "open",
        "owner",
        "phase",
        "referee",
        "source",
        "veto_reason",
    )

    def __init__(self) -> None:
        self.owner = "context"
        self.source: str | None = None
        self.phase: Phase | None = None
        self.referee: Referee | None = None
        self.choices: Mapping[str, Any] | None = None
        self.open = True
        self.veto_reason: str | None = None

    def reset(self) -> None:
        self.source = None
        self.phase = None
        self.open = True
        self.veto_reason = None


def _acting_source(frame: _Frame, action: str) -> str:
    """The source to attribute `action` to, or `PhaseError` when the context is
    closed or has no source stamped."""

    if not frame.open:
        raise PhaseError(
            f"{action} on a {frame.owner} whose moment has passed. A context is "
            "live only while its hook is dispatching; because contexts are "
            "pooled, holding on to one and mutating it later reaches an event "
            "that is over — or somebody else's."
        )
    source = frame.source
    if source is None:
        raise PhaseError(
            f"{action} on a {frame.owner} with nothing stamped on it. The "
            "dispatcher stamps the acting source before every handler so that "
            "provenance is automatic; a mutation with nobody to attribute it to "
            "is the engine reaching into a context it has not entered."
        )
    return source


_VETO_PHASES: Final = frozenset({Phase.EARLY, Phase.FINAL})

_T = TypeVar("_T")


def _locked_setattr(self: object, name: str, value: object) -> NoReturn:
    raise AttributeError(
        f"{type(self).__name__} is attribute-locked: assigning {name!r} is not "
        "how a feature changes an event. Call a mutator — ctx.damage.add(...), "
        "ctx.grant_advantage(...), ctx.apply_effect(...) — so that your change "
        "is added to what other features contributed instead of replacing it "
        "(DESIGN.md § Contexts are attribute-locked)."
    )


def _uncompiled_reopen(self: object, **fields: object) -> NoReturn:
    """The `reopen()` a context class that escaped `@_context` is left holding.
    Raises `EngineAssemblyError` (`docs/decisions.md` § w0i)."""
    raise EngineAssemblyError(
        f"{type(self).__name__} has no compiled reopen(). Every context "
        "class is built by the @_context decorator, which generates one "
        "from the field list; a class that reached here was declared some "
        "other way."
    )


@dataclass_transform(frozen_default=True, kw_only_default=True, eq_default=False)
def _context(cls: type[_T]) -> type[_T]:
    """Make a context class: frozen, slotted, keyword-only, identity-compared,
    with a locked `__setattr__` and a compiled `reopen()` (`docs/decisions.md`
    § w0f)."""
    made = dataclass(frozen=True, slots=True, kw_only=True, eq=False)(cls)
    made.__setattr__ = _locked_setattr  # type: ignore[method-assign]
    fields = dataclasses.fields(made)  # type: ignore[arg-type]
    made._field_names = frozenset(f.name for f in fields)  # type: ignore[attr-defined]
    bags: list[str] = []
    owned: list[str] = []
    travelling: list[str] = []
    required: list[str] = []
    defaults: list[tuple[str, object]] = []
    for spec in fields:
        # Typed as `object` because `default_factory` is a callable union that
        # mypy narrows past `type` into nothing at all.
        factory: object = spec.default_factory
        annotation: object = spec.type
        if isinstance(factory, type) and issubclass(factory, _Bag):
            bags.append(spec.name)
            owned.append(spec.name)
            if factory.TRAVELS:
                travelling.append(spec.name)
        elif isinstance(annotation, type) and issubclass(annotation, _Bag):
            # A bag with nowhere to come from is one this context does not own.
            bags.append(spec.name)
            required.append(spec.name)
        elif factory is not dataclasses.MISSING:
            pass  # `_frame` and `_pending`: reset in place by `reopen()`.
        elif spec.default is not dataclasses.MISSING:
            defaults.append((spec.name, spec.default))
        else:
            required.append(spec.name)
    made._bag_fields = tuple(bags)  # type: ignore[attr-defined]
    made._owned_bags = tuple(owned)  # type: ignore[attr-defined]
    made._required_fields = tuple(required)  # type: ignore[attr-defined]
    made._defaulted_fields = tuple(defaults)  # type: ignore[attr-defined]
    made.reopen = _make_reopen(  # type: ignore[attr-defined]
        made,
        required,
        defaults,
        owned,
        [b for b in bags if b in required],
        travelling,
    )
    return made


def _make_reopen(
    made: type,
    required: Sequence[str],
    defaults: Sequence[tuple[str, object]],
    owned_bags: Sequence[str],
    handed_bags: Sequence[str],
    travelling_bags: Sequence[str],
) -> Callable[..., None]:
    """Compile this context class's `reopen()` — see `Context.reopen`.

    The fields are keyword-only parameters, so a missing or unknown field is a
    `TypeError` from argument binding (`docs/decisions.md` § w0i).
    """
    parameters = list(required)
    namespace: dict[str, object] = {}
    lines = []
    for name in required:
        namespace[f"_set_{name}"] = getattr(made, name).__set__
        lines.append(f"    _set_{name}(self, {name})")
    for name, default in defaults:
        parameters.append(f"{name}=_default_{name}")
        namespace[f"_default_{name}"] = default
        namespace[f"_set_{name}"] = getattr(made, name).__set__
        lines.append(f"    _set_{name}(self, {name})")
    lines.append("    frame = self._frame")
    lines.append("    frame.source = None")
    lines.append("    frame.phase = None")
    lines.append("    frame.open = True")
    lines.append("    frame.veto_reason = None")
    lines.append("    self._pending.clear()")
    for name in handed_bags:
        # A handed bag is rebound, never cleared: it holds the event's damage.
        # `_Bag._bind()`, written out for the hot path.
        lines.append(f"    {name}._frame = frame")
    for name in owned_bags:
        lines.append(f"    _bag = self.{name}")
        lines.append("    if _bag._touched:")
        lines.append("        _bag.clear()")
        lines.append("        _bag._touched = False")
        if name in travelling_bags:
            lines.append("    _bag._frame = frame")
    # `RoundContext` and its kin carry one field or none, and `def f(self, *,)`
    # is a syntax error rather than an empty keyword list.
    signature = "self, *, " + ", ".join(parameters) if parameters else "self"
    body = "\n".join(lines)
    source = f"def reopen({signature}) -> None:\n{body}\n"
    exec(source, namespace)  # noqa: S102 — built here from this class's own
    # field names, which come from the class body and never from input.
    reopen: Callable[..., None] = namespace["reopen"]  # type: ignore[assignment]
    reopen.__qualname__ = f"{made.__name__}.reopen"
    reopen.__doc__ = (
        f"Rebind this pooled {made.__name__} to a new event. Every field it "
        "does not default must be named; see `Context.reopen`."
    )
    return reopen


@_context
class Context:
    """What every hook hands its handlers: the lifecycle every mutator is
    checked against, the veto, and the queue of effects.

    **Effects are queued, not applied.** `ctx.apply_effect(...)` appends; the
    engine drains the queue after the dispatch, so an effect applied during a
    hook never runs in that hook — the snapshot rule (`docs/decisions.md`
    § w0g, § w1c).
    """

    _field_names: ClassVar[frozenset[str]] = frozenset()
    _bag_fields: ClassVar[tuple[str, ...]] = ()
    _owned_bags: ClassVar[tuple[str, ...]] = ()
    _required_fields: ClassVar[tuple[str, ...]] = ()
    _defaulted_fields: ClassVar[tuple[tuple[str, object], ...]] = ()

    _frame: _Frame = field(default_factory=_Frame, repr=False)
    # Whom each effect is for, and the source that queued it.
    _pending: list[tuple[Combatant, Effect, str]] = field(
        default_factory=list, repr=False
    )

    def __init_subclass__(cls, **kwargs: object) -> None:
        """Leave every subclass holding a `reopen()` that raises until
        `@_context` replaces it; a subclass declaring its own `reopen` keeps it
        (`docs/decisions.md` § w0i)."""
        # Not zero-argument `super()`, whatever UP008 says: `@_context`
        # re-creates this class to add slots, so a bare `super()`'s `__class__`
        # cell points at the discarded class and every subclass raises
        # `TypeError` at class creation.
        super(Context, cls).__init_subclass__(**kwargs)  # noqa: UP008
        if "reopen" not in cls.__dict__:
            cls.reopen = _uncompiled_reopen  # type: ignore[method-assign]

    def __post_init__(self) -> None:
        self._frame.owner = type(self).__name__
        self._bind_bags()

    def _bind_bags(self) -> None:
        """Point every bag on this context, owned or handed in, at this
        context's frame."""
        frame = self._frame
        for name in self._bag_fields:
            bag: _Bag = getattr(self, name)
            bag._bind(frame)

    # -- the dispatcher's side; features never call these --------------------

    def stamp(self, source: str | None, phase: Phase | None) -> None:
        """Name the source about to run, and the band it declared.

        Every mutation made while the stamp stands is attributed to `source`.
        `phase=None` is the engine's own seeding, from which `veto()` refuses; a
        `source` of `None` releases the stamp (`docs/decisions.md` § w0g).
        """
        frame = self._frame
        frame.source = source
        frame.phase = phase

    def stamped(self) -> tuple[str | None, Phase | None]:
        """The stamp currently standing, for a dispatcher to restore afterwards."""
        frame = self._frame
        return frame.source, frame.phase

    def close(self) -> None:
        """End the moment. Every mutator raises `PhaseError` from here on."""
        frame = self._frame
        frame.open = False
        frame.source = None
        frame.phase = None

    def reopen(self, **fields: object) -> None:
        """Rebind a pooled context to a new event and clear what it accumulated.

        **Demands every field the context does not default** — a missing one
        is a `TypeError`. Defaulted fields go back to their defaults, bags this
        context created are cleared in place, and a bag it was handed is
        required and rebound rather than cleared. Reopens the frame and empties
        the effect queue.

        Each context class replaces this with a version compiled by
        `_make_reopen`; this body runs only for a class that escaped
        `@_context`, and raises (`docs/decisions.md` § w0f, § w0i).
        """
        _uncompiled_reopen(self, **fields)

    # -- what a feature may do -----------------------------------------------

    def veto(self, reason: str) -> None:
        """Halt the chain: this event does not happen.

        Raises `PhaseError` from any band but `EARLY` or `FINAL` (DESIGN.md
        § Ordering).
        """
        frame = self._frame
        source = _acting_source(frame, "ctx.veto()")
        if frame.phase not in _VETO_PHASES:
            band = "no band" if frame.phase is None else frame.phase.name
            raise PhaseError(
                f"{source} vetoed from {band}: only EARLY and FINAL handlers may "
                "halt the chain. A NORMAL or LATE handler that cancels an event "
                "deletes the contributions of everything ordered after it — "
                "declare phase=Phase.EARLY if this handler's job is to gate."
            )
        frame.veto_reason = f"{source}: {reason}"

    def apply_effect(self, target: Combatant, effect: Effect) -> None:
        """Queue an effect to be applied to `target` once this event is over."""
        source = _acting_source(self._frame, "ctx.apply_effect()")
        self._pending.append((target, effect, source))

    def follow_up(self, request: FollowUp) -> None:
        """Ask the engine to do `request` once this event is over.

        Follow-ups happen once each, in the order asked. One that is no longer
        possible by then does nothing; one that names a creature outside the
        encounter raises `EngineAssemblyError`.
        """
        source = _acting_source(self._frame, "ctx.follow_up()")
        self._referee("ctx.follow_up()").ask(source, request)

    def roll_dice(self, dice: str | Dice) -> int:
        """Throw `dice` now, on the encounter's generator, and return the
        total. The throw is logged."""
        source = _acting_source(self._frame, "ctx.roll_dice()")
        thrown = dice if isinstance(dice, Dice) else Dice.parse(dice)
        return self._referee("ctx.roll_dice()").roll(source, thrown)

    def roll_save(
        self,
        creature: Combatant,
        ability: Ability,
        *,
        dc: int,
        by: Combatant | None,
        against: Against = UNNAMED,
    ) -> bool:
        """Have `creature` make a saving throw now, while this event is still
        open, and return whether it succeeded: for a save this event waits on.
        One whose result comes after the event is a `ForceSave`. `by` is who
        forces it, or `None` for nobody. Raises `EngineAssemblyError` for a
        creature that is not in the encounter."""
        source = _acting_source(self._frame, "ctx.roll_save()")
        referee = self._referee("ctx.roll_save()")
        return referee.save(source, creature, ability, dc=dc, by=by, against=against)

    def _referee(self, action: str) -> Referee:
        referee = self._frame.referee
        if referee is None:
            raise EngineAssemblyError(
                f"{self._frame.source} called {action} on a creature in no "
                "encounter; the World it is seated in is what answers."
            )
        return referee

    # -- what anyone may read ------------------------------------------------

    @property
    def choices(self) -> Mapping[str, Any]:
        """The `with:` parameters of the policy's entry that let this gated
        handler act, by name. Raises `FeatureContractError` in a handler with
        no gate, which no entry answered."""
        choices = self._frame.choices
        if choices is None:
            raise FeatureContractError(
                f"{self._frame.source} read ctx.choices in a handler that no "
                "policy entry answered; only a handler declared with gate= has "
                "an entry to read"
            )
        return choices

    @property
    def vetoed(self) -> bool:
        """True once a handler has halted the chain."""
        return self._frame.veto_reason is not None

    @property
    def veto_reason(self) -> str | None:
        """Who vetoed and why, or `None`."""
        return self._frame.veto_reason

    @property
    def pending_effects(self) -> tuple[tuple[Combatant, Effect], ...]:
        """The effects queued during this event, for the engine to apply."""
        return tuple((target, effect) for target, effect, _ in self._pending)


@_context
class D20TestContext(Context):
    """A context for a D20 Test: attack, check, save, initiative, death save,
    concentration. Carries advantage, a `bonus` to the total, and the `roll`
    itself, which has not been thrown yet."""

    _advantage: AdvantageLedger = field(default_factory=AdvantageLedger, repr=False)
    bonus: ModifierBag = field(default_factory=ModifierBag)
    roll: D20Roll = field(default_factory=D20Roll)

    def grant_advantage(self, reason: str) -> None:
        """Ask for advantage on this roll. Idempotent and order-independent."""
        self._advantage.grant(reason)

    def impose_disadvantage(self, reason: str) -> None:
        """Impose disadvantage on this roll. Cancels any advantage, once."""
        self._advantage.impose(reason)

    def forbid_advantage(self) -> None:
        """Let no source, present or later, give this roll advantage: for a
        roll that cannot have it, and for a roller who forgoes it."""
        self._advantage.forbid_advantage()

    def forbid_disadvantage(self) -> None:
        """Let no source, present or later, give this roll disadvantage."""
        self._advantage.forbid_disadvantage()

    def ignore_advantage(self, cause: str) -> None:
        """Take one source of advantage off this roll, whenever it is granted.
        `cause` is the source's id or the reason it gave."""
        self._advantage.ignore_advantage(cause)

    def ignore_disadvantage(self, cause: str) -> None:
        """Take one source of disadvantage off this roll, whenever it is
        imposed. `cause` is the source's id or the reason it gave; the
        engine's own reasons are in `rules/constants.py`."""
        self._advantage.ignore_disadvantage(cause)

    @property
    def had_advantage(self) -> bool:
        """True when the roll is made with advantage, cancellation applied."""
        return self._advantage.edge() > 0

    @property
    def had_disadvantage(self) -> bool:
        """True when the roll is made with disadvantage, cancellation applied."""
        return self._advantage.edge() < 0

    @property
    def advantage_sources(self) -> tuple[str, ...]:
        """Every reason advantage was granted, those taken away included, for
        the log."""
        return self._advantage.advantage_sources

    @property
    def disadvantage_sources(self) -> tuple[str, ...]:
        """Every reason disadvantage was imposed, those taken away included,
        for the log."""
        return self._advantage.disadvantage_sources


@_context
class CreatureTestContext(D20TestContext):
    """`on_observed_test` — OBSERVER: `creature` is about to make a D20 Test
    that is not an attack roll.

    What a handler is handed is the context of that test, of the class its
    roller's own hook has: `AbilityCheckContext`, `InitiativeContext`,
    `SavingThrowContext`, `DeathSaveContext` or `ConcentrationCheckContext`. A
    handler that wants one kind asks with `isinstance()`.
    """

    creature: Combatant


# --- Two more ledgers, for the two events a handler can overrule ------------


class MitigationLedger(_Bag):
    """Everything a victim's handlers did to incoming damage before it landed.

    Recorded, never applied. The three type collections are **sets**, so a type
    is resisted once however many handlers grant it; `_halvings` is a **list**,
    so two halvings halve twice (`docs/decisions.md` § w0g2, § w1e).
    """

    __slots__ = (
        "_halvings",
        "_immune",
        "_reductions",
        "_resist",
        "_vulnerable",
        "_wards",
    )

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._resist: set[DamageType] = set()
        self._immune: set[DamageType] = set()
        self._vulnerable: set[DamageType] = set()
        self._reductions: list[Reduction] = []
        self._halvings: list[str] = []
        self._wards: list[Ward] = []

    def resist(self, damage_type: DamageType) -> None:
        self._acting_source("ctx.add_resistance()")
        self._resist.add(damage_type)

    def immune(self, damage_type: DamageType) -> None:
        self._acting_source("ctx.add_immunity()")
        self._immune.add(damage_type)

    def vulnerable(self, damage_type: DamageType) -> None:
        self._acting_source("ctx.add_vulnerability()")
        self._vulnerable.add(damage_type)

    @property
    def untouched(self) -> bool:
        """True when nothing has been recorded."""
        return not (
            self._resist
            or self._immune
            or self._vulnerable
            or self._reductions
            or self._halvings
            or self._wards
        )

    def reduce(
        self,
        dice: str | Dice | None,
        flat: int,
        types: Collection[DamageType] | None,
    ) -> Reduction:
        source = self._acting_source("ctx.reduce()")
        only = None if types is None else frozenset(types)
        reduction = Reduction(_as_dice(dice), flat, source, only)
        if (reduction.dice is None and reduction.flat == 0) or only == frozenset():
            raise ValueError(f"{source} reduced damage by nothing")
        self._reductions.append(reduction)
        return reduction

    def halve(self, reason: str) -> None:
        self._halvings.append(f"{self._acting_source('ctx.halve()')}: {reason}")

    def absorb(self, ward: Ward) -> None:
        source = self._acting_source("ctx.absorb()")
        if not ward.absorbs:
            raise ValueError(
                f"{source} absorbed damage with {ward!r}, whose spec does not say "
                "`absorbs=True`: nothing that prices this creature would count it"
            )
        self._wards.append(ward)

    @property
    def resistances(self) -> frozenset[DamageType]:
        return frozenset(self._resist)

    @property
    def immunities(self) -> frozenset[DamageType]:
        return frozenset(self._immune)

    @property
    def vulnerabilities(self) -> frozenset[DamageType]:
        return frozenset(self._vulnerable)

    @property
    def reductions(self) -> tuple[Reduction, ...]:
        return tuple(self._reductions)

    @property
    def halvings(self) -> tuple[str, ...]:
        return tuple(self._halvings)

    @property
    def wards(self) -> tuple[Ward, ...]:
        return tuple(self._wards)

    def clear(self) -> None:
        self._resist.clear()
        self._immune.clear()
        self._vulnerable.clear()
        self._reductions.clear()
        self._halvings.clear()
        self._wards.clear()


class OverrideLedger(_Bag):
    """A yes/no claim handlers can make about an outcome the engine would
    otherwise apply: "this creature stays up", "this save succeeds".

    Every claim's reason is kept, in order; one claim is enough to hold.
    """

    __slots__ = ("_reasons",)

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._reasons: list[str] = []

    def claim(self, action: str, reason: str) -> None:
        self._reasons.append(f"{self._acting_source(action)}: {reason}")

    @property
    def claimed(self) -> bool:
        return bool(self._reasons)

    @property
    def reasons(self) -> tuple[str, ...]:
        return tuple(self._reasons)

    def clear(self) -> None:
        self._reasons.clear()


class SurvivalLedger(OverrideLedger):
    """The claims that keep a creature up, and the hit points it is left."""

    __slots__ = ("_hit_points",)

    def __init__(self) -> None:
        OverrideLedger.__init__(self)
        self._hit_points = 0

    def survive(self, reason: str, hit_points: int) -> None:
        self.claim("ctx.prevent()", reason)
        self._hit_points = max(self._hit_points, hit_points)

    @property
    def hit_points(self) -> int:
        return self._hit_points

    def clear(self) -> None:
        OverrideLedger.clear(self)
        self._hit_points = 0


class MasteryLedger(_Bag):
    """What handlers did to the mastery property one attack uses.

    A swap replaces the weapon's own, the latest one standing; an addition is
    kept beside whichever that is, in either order.
    """

    __slots__ = ("_added", "_swapped")

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._added: list[Mastery] = []
        self._swapped: Mastery | None = None

    def swap(self, mastery: Mastery) -> None:
        self._acting_source("ctx.swap_mastery()")
        self._swapped = mastery

    def add(self, mastery: Mastery) -> None:
        self._acting_source("ctx.add_mastery()")
        self._added.append(mastery)

    def settled(self, own: Mastery | None) -> frozenset[Mastery]:
        """The properties in use, for a weapon whose own is `own`."""
        first = own if self._swapped is None else self._swapped
        return frozenset(self._added if first is None else (first, *self._added))

    def clear(self) -> None:
        self._added.clear()
        self._swapped = None


# --- Timeline ---------------------------------------------------------------


@_context
class EncounterContext(Context):
    """`on_encounter_start` / `on_encounter_end` — GLOBAL: the fight itself."""

    combatants: tuple[Combatant, ...]


@_context
class InitiativeContext(CreatureTestContext):
    """`on_initiative_roll` — SELF: the owner rolls for its seat. The roll is
    then handed to `on_check_resolved`."""


@_context
class RoundContext(Context):
    """`on_round_start` / `on_round_end` — GLOBAL: a round of the encounter."""

    round: int


@_context
class TurnContext(Context):
    """`on_turn_start` / `on_turn_end` — SELF: the owner's turn; and
    `on_observed_turn_start` / `on_observed_turn_end` — OBSERVER: another's.

    `Reset.OWN_TURN` budgets are already back when `on_turn_start` runs
    (`core/timeline.py`).
    """

    creature: Combatant
    time: TimeKey


@_context
class RestContext(Context):
    """`on_short_rest` / `on_long_rest` — SELF: the owner rests; `is_long_rest`
    tells the two apart."""

    creature: Combatant
    is_long_rest: bool


# --- Attack -----------------------------------------------------------------


@_context
class AttackDeclaredContext(D20TestContext):
    """`on_declare_attack` (SELF), `on_incoming_attack_declared` (TARGET), then
    `on_observed_attack_declared` (OBSERVER) — one attack, before the roll, seen
    from each end and by everyone else.

    `bonus` is added to the attack roll; `ac_bonus` to the defender's AC.
    `ranged` is whether this is a ranged attack, which a Thrown melee weapon
    makes too. `attack_action`, `opportunity` and `light` say it is part of
    the Attack action, an Opportunity Attack, and the Light property's extra
    attack; `spell` is the spell whose attack it is.

    Every later context of the same attack carries this one as `attack`, to
    read: its mutators raise `PhaseError` by then (`docs/decisions.md` § w3q).
    """

    attacker: Combatant
    defender: Combatant
    weapon: Weapon | None
    ability: Ability
    ranged: bool
    attack_action: bool = False
    opportunity: bool = False
    light: bool = False
    spell: Spell | None = None
    roll: AttackRoll = field(default_factory=AttackRoll)
    ac_bonus: ModifierBag = field(default_factory=ModifierBag)
    _critical: OverrideLedger = field(default_factory=OverrideLedger, repr=False)
    _mastery: MasteryLedger = field(default_factory=MasteryLedger, repr=False)

    def make_critical(self, reason: str) -> None:
        """Make this attack a Critical Hit if it hits, whatever is rolled."""
        self._critical.claim("ctx.make_critical()", reason)

    def swap_mastery(self, mastery: Mastery) -> None:
        """Use `mastery` for this attack instead of the weapon's own."""
        self._mastery.swap(mastery)

    def add_mastery(self, mastery: Mastery) -> None:
        """Use `mastery` for this attack beside the weapon's own."""
        self._mastery.add(mastery)

    @property
    def critical_if_hit(self) -> bool:
        """True once a handler has called `make_critical()`."""
        return self._critical.claimed

    @property
    def critical_by(self) -> tuple[str, ...]:
        return self._critical.reasons

    @property
    def masteries(self) -> frozenset[Mastery]:
        """The mastery properties this attack uses, the weapon's own included.
        Whether the attacker can use them is not asked."""
        weapon = self.weapon
        return self._mastery.settled(None if weapon is None else weapon.mastery)

    @property
    def thrown(self) -> bool:
        """Whether the weapon is thrown."""
        weapon = self.weapon
        return self.ranged and weapon is not None and weapon.has(WeaponProperty.THROWN)

    @property
    def distance_ft(self) -> int:
        """Feet between the attacker and the defender."""
        return self.attacker.distance_to(self.defender)


@_context
class AttackRollContext(Context):
    """`on_attack_rolled` — SELF, then `on_observed_attack_rolled` — OBSERVER:
    the d20 is on the table, AC not yet consulted.

    `roll` can still be changed; `attack` is its declaration.
    `crit_threshold` is the attacker's derived stat and has no mutator
    (`docs/decisions.md` § w1a).
    """

    attacker: Combatant
    defender: Combatant
    weapon: Weapon | None
    roll: AttackRoll
    crit_threshold: int
    attack: AttackDeclaredContext

    @property
    def is_critical(self) -> bool:
        """Whether this attack is a Critical Hit if it hits: the natural roll
        met the attacker's threshold, or a handler made it one."""
        return self.roll.natural >= self.crit_threshold or self.attack.critical_if_hit


@_context
class HitContext(Context):
    """`on_hit_taken` (TARGET), `on_observed_hit` (OBSERVER), then `on_hit`
    (SELF) — the attack landed.

    The defender answers first, then the observers while it is still a hit;
    each may turn it into a miss, through `make_miss()` or by lowering `roll`;
    `on_hit` then does not run, and `on_miss` does if it has not. By `on_hit`
    the roll is settled.

    `damage` is the attack's own bag, handed in; a rider added here is rolled
    with the rest of the attack's damage, and only if the attack still hits.
    `attack` is its declaration.
    """

    attacker: Combatant
    defender: Combatant
    weapon: Weapon | None
    roll: AttackRoll
    damage: DamageBag
    attack: AttackDeclaredContext

    def make_miss(self, reason: str) -> None:
        """Make this attack miss instead, whatever was rolled."""
        self.roll._turn(hits=False, action="ctx.make_miss()", reason=reason)

    @property
    def outcome(self) -> Outcome:
        """How the attack resolves as it now stands: a miss once a handler has
        turned it."""
        return self.roll.outcome

    @property
    def is_critical(self) -> bool:
        """`outcome.is_critical`."""
        return self.roll.outcome.is_critical


@_context
class MissContext(Context):
    """`on_miss` — SELF, then `on_observed_miss` — OBSERVER, while it is still
    a miss: the attack did not land.

    A handler may still turn it into a hit, through `make_hit()` or by raising
    `roll`. `damage` is the attack's own bag, handed in, for damage dealt on a
    miss (`docs/decisions.md` § w1f); what is added here is dealt only if the
    attack ends as a miss. `attack` is its declaration.
    """

    attacker: Combatant
    defender: Combatant
    weapon: Weapon | None
    roll: AttackRoll
    damage: DamageBag
    attack: AttackDeclaredContext

    def make_hit(self, reason: str) -> None:
        """Make this attack hit instead, whatever was rolled."""
        self.roll._turn(hits=True, action="ctx.make_hit()", reason=reason)

    @property
    def outcome(self) -> Outcome:
        """How the attack resolves as it now stands: a hit once a handler has
        turned it."""
        return self.roll.outcome


@_context
class AttackResolvedContext(Context):
    """`on_attack_resolved` — SELF, then `on_observed_attack_resolved` —
    OBSERVER: the attack is over, hit or miss.

    `attack` is its declaration."""

    attacker: Combatant
    defender: Combatant
    weapon: Weapon | None
    outcome: Outcome
    damage_dealt: int
    attack: AttackDeclaredContext


# --- Damage -----------------------------------------------------------------


@_context
class DamageRollContext(Context):
    """`on_damage_roll` — SELF: the attacker builds the damage.

    `is_critical` is for reading only: the engine doubles the dice of every
    part on a critical hit. `attack` is the attack's declaration.
    """

    attacker: Combatant
    defender: Combatant
    weapon: Weapon | None
    is_critical: bool
    damage: DamageBag
    attack: AttackDeclaredContext


@_context
class DamageRolledContext(Context):
    """`on_damage_rolled` — SELF: the attacker's damage dice are on the table.

    `thrown` holds them, to reroll; what the damage is made of was settled at
    `on_damage_roll`. `attack` is the attack's declaration.
    """

    attacker: Combatant
    defender: Combatant
    weapon: Weapon | None
    is_critical: bool
    thrown: DamageThrow
    attack: AttackDeclaredContext


@_context
class SpellDamageRollContext(Context):
    """`on_spell_damage_roll` — SELF: the caster builds a spell's damage,
    whether a saving throw, an attack or neither decides who takes it.

    `targets` are who the one roll is for, and `slot_level` 0 for a cantrip.
    """

    caster: Combatant
    spell: Spell
    slot_level: int
    targets: tuple[Combatant, ...]
    damage: DamageBag


@_context
class SpellDamageRolledContext(Context):
    """`on_spell_damage_rolled` — SELF: the dice of a spell's damage are on the
    table.

    `thrown` holds them, to reroll; what the damage is made of was settled at
    `on_spell_damage_roll`, whose other fields these are.
    """

    caster: Combatant
    spell: Spell
    slot_level: int
    targets: tuple[Combatant, ...]
    thrown: DamageThrow


@_context
class IncomingDamageContext(Context):
    """`on_incoming_damage` — TARGET: the victim's one chance to change it; then
    `on_observed_damage` — OBSERVER: everyone else's.

    `amounts` is the damage already rolled, per type. Everything a handler does
    here is recorded in `mitigation`, never applied (`docs/decisions.md` § w0f,
    § w1e). `attack` is the declaration of the attack that dealt it, `None` for
    damage no attack roll dealt, and `is_hit` whether that attack hit: damage
    on a miss carries an `attack` and is not a hit's.
    """

    defender: Combatant
    attacker: Combatant | None
    amounts: Mapping[DamageType, int]
    attack: AttackDeclaredContext | None = None
    is_hit: bool = False
    _mitigation: MitigationLedger = field(default_factory=MitigationLedger, repr=False)

    def add_resistance(self, damage_type: DamageType) -> None:
        """Resist `damage_type` for this instance of damage. Idempotent."""
        self._mitigation.resist(damage_type)

    def add_immunity(self, damage_type: DamageType) -> None:
        """Take no damage of `damage_type` from this instance."""
        self._mitigation.immune(damage_type)

    def add_vulnerability(self, damage_type: DamageType) -> None:
        """Take double `damage_type` damage from this instance."""
        self._mitigation.vulnerable(damage_type)

    def reduce(
        self,
        *,
        dice: str | Dice | None = None,
        flat: int = 0,
        types: Collection[DamageType] | None = None,
    ) -> Reduction:
        """Record a reduction of the whole hit, or of the damage of `types`
        alone (`docs/decisions.md` § w1e, § w3s)."""
        return self._mitigation.reduce(dice, flat, types)

    def halve(self, reason: str) -> None:
        """Record a halving of the whole hit (`docs/decisions.md` § w1e)."""
        self._mitigation.halve(reason)

    def absorb(self, ward: Ward) -> None:
        """Let `ward` take what is left of this damage after every defence,
        before the owner's temporary hit points. A second ward takes what the
        first could not."""
        self._mitigation.absorb(ward)

    @property
    def mitigation(self) -> MitigationLedger:
        """What the handlers recorded, for the engine to apply."""
        return self._mitigation

    @property
    def total(self) -> int:
        """The sum of `amounts`, before any mitigation."""
        return sum(self.amounts.values())


@_context
class DamageTakenContext(Context):
    """`on_damage_taken` — TARGET: what actually landed, after the order ran.
    What a ward absorbed is not in `amount`."""

    defender: Combatant
    attacker: Combatant | None
    amount: int
    damage_types: frozenset[DamageType]


@_context
class ReducedToZeroContext(Context):
    """`on_reduced_to_zero` — TARGET: the owner drops to 0 hit points; then
    `on_observed_drop` — OBSERVER, while nothing has prevented it: another does.

    `overflow` is the damage left over past 0.
    """

    defender: Combatant
    attacker: Combatant | None
    overflow: int
    _survival: SurvivalLedger = field(default_factory=SurvivalLedger, repr=False)

    def prevent(self, reason: str, *, hit_points: int = 1) -> None:
        """Stay up at `hit_points` instead of dropping. Of several, the most
        stands, and no more than the owner's maximum."""
        if hit_points < 1:
            raise ValueError(f"nothing stays up at {hit_points} hit points")
        self._survival.survive(reason, hit_points)

    @property
    def prevented(self) -> bool:
        """True when a handler kept the creature up."""
        return self._survival.claimed

    @property
    def hit_points_left(self) -> int:
        """What a handler kept the creature up at, or 0."""
        return self._survival.hit_points

    @property
    def prevented_by(self) -> tuple[str, ...]:
        return self._survival.reasons


@_context
class KillContext(Context):
    """`on_kill` — SELF: the owner dropped a creature to 0."""

    killer: Combatant
    victim: Combatant


# --- Healing & dying --------------------------------------------------------


@_context
class HealContext(Context):
    """`on_healing_given` — SELF: the owner is `healer`; then `on_heal` —
    TARGET: the owner regains hit points.

    `healing` is what `creature` regains, its dice not yet thrown; `spell` is
    the spell that heals and `slot_level` the slot it was cast with, `None` for
    healing that is no spell's (`docs/decisions.md` § w0e, § w3w)."""

    creature: Combatant
    healer: Combatant | None
    spell: Spell | None = None
    slot_level: int | None = None
    healing: HealingBag = field(default_factory=HealingBag)


@_context
class TempHpContext(Context):
    """`on_temp_hp_gained` — TARGET: the owner gains temporary hit points.

    Observational: `amount` is already decided, and `replaced` is the pool it
    displaced.
    """

    creature: Combatant
    amount: int
    replaced: int


@_context
class DeathSaveContext(CreatureTestContext):
    """`on_death_save` — SELF: the owner rolls a death saving throw. The roll
    is then handed to `on_save_resolved`."""


@_context
class StabilizeContext(Context):
    """`on_stabilize` — SELF: the owner stops dying without regaining hit points."""

    creature: Combatant


# --- Checks & saves ---------------------------------------------------------


@_context
class AbilityCheckContext(CreatureTestContext):
    """`on_ability_check` — SELF: the owner makes an ability check.

    `skill` is the skill's name or `None` for a bare ability check; `dc` is
    `None` for a contested check, which has no fixed number to beat; `against`
    is what it is made against, and `requires` the sense it cannot be made
    without.
    """

    ability: Ability
    skill: str | None = None
    dc: int | None = None
    against: Against = UNNAMED
    requires: Sense | None = None


class Favour(NamedTuple):
    """Advantage, or Disadvantage, that the creature forcing a save gave one
    target of it, and the source that gave it."""

    target: Combatant
    source: str
    reason: str
    advantage: bool


class FavourLedger(_Bag):
    """Which targets of a forced save were given Advantage or Disadvantage."""

    __slots__ = ("_favours",)

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._favours: list[Favour] = []

    def give(
        self, action: str, target: Combatant, reason: str, *, advantage: bool
    ) -> None:
        source = self._acting_source(action)
        self._favours.append(Favour(target, source, reason, advantage))

    @property
    def favours(self) -> tuple[Favour, ...]:
        return tuple(self._favours)

    def clear(self) -> None:
        self._favours.clear()


class TargetLedger(_Bag):
    """The targets handlers took out of one spell or one forced save."""

    __slots__ = ("_dropped",)

    def __init__(self) -> None:
        _Bag.__init__(self)
        self._dropped: list[tuple[Combatant, str]] = []

    def drop(self, target: Combatant, reason: str) -> None:
        source = self._acting_source("ctx.drop_target()")
        self._dropped.append((target, f"{source}: {reason}"))

    def holds(self, target: Combatant) -> bool:
        return any(target is dropped for dropped, _ in self._dropped)

    @property
    def reasons(self) -> tuple[str, ...]:
        return tuple(reason for _, reason in self._dropped)

    def clear(self) -> None:
        self._dropped.clear()


@_context
class ForcedSaveContext(Context):
    """`on_forced_save` — SELF: the owner is making somebody else save.
    `chosen` are those it was to make save, and `targets` those no handler has
    taken out.
    `dc_bonus` is added to the DC; `against` is what the save is against, and
    `halves_damage` whether a success halves the damage of what forces it;
    `damaging` is whether that deals damage at all."""

    creature: Combatant
    chosen: tuple[Combatant, ...]
    ability: Ability
    dc: int
    against: Against = UNNAMED
    halves_damage: bool = False
    damaging: bool = False
    dc_bonus: ModifierBag = field(default_factory=ModifierBag)
    _favours: FavourLedger = field(default_factory=FavourLedger, repr=False)
    _dropped: TargetLedger = field(default_factory=TargetLedger, repr=False)

    @property
    def targets(self) -> tuple[Combatant, ...]:
        """Who still has to save."""
        return tuple(each for each in self.chosen if not self._dropped.holds(each))

    def drop_target(self, target: Combatant, reason: str) -> None:
        """Leave `target` out of what forces the save: it rolls nothing and
        nothing happens to it. Raises `ValueError` for a creature that was not
        to save."""
        if not any(target is each for each in self.chosen):
            raise ValueError(f"{target.name} is not a target of this save")
        self._dropped.drop(target, reason)

    @property
    def dropped_by(self) -> tuple[str, ...]:
        """Who took a target out, and why."""
        return self._dropped.reasons

    def grant_advantage(self, target: Combatant, reason: str) -> None:
        """Give `target`, one of `chosen`, Advantage on its save."""
        self._favour("ctx.grant_advantage()", target, reason, advantage=True)

    def impose_disadvantage(self, target: Combatant, reason: str) -> None:
        """Give `target`, one of `chosen`, Disadvantage on its save."""
        self._favour("ctx.impose_disadvantage()", target, reason, advantage=False)

    def _favour(
        self, action: str, target: Combatant, reason: str, *, advantage: bool
    ) -> None:
        if not any(target is each for each in self.chosen):
            raise ValueError(f"{action} on {target.name}, who is not making the save")
        self._favours.give(action, target, reason, advantage=advantage)

    @property
    def favours(self) -> tuple[Favour, ...]:
        """What each target was given, for the engine to apply."""
        return self._favours.favours


@_context
class SavingThrowContext(CreatureTestContext):
    """`on_saving_throw` — TARGET: the owner rolls the save, against what
    `against` names. `halves_damage` is whether a success halves the damage of
    what forced it."""

    ability: Ability
    dc: int
    imposed_by: Combatant | None
    against: Against = UNNAMED
    halves_damage: bool = False


@_context
class D20ResolvedContext(Context):
    """`on_observed_test_resolved` — OBSERVER: `creature`'s check or saving
    throw is rolled; `roll` can still be changed, and the result declared
    either way. What a handler is handed is the `CheckResolvedContext` or
    `SaveResolvedContext` its roller's own hook had.

    `succeeded` and `failed` follow every change, so a handler that spends
    something on a failure asks `failed` first. A test with no `dc` neither
    succeeds nor fails.
    """

    creature: Combatant
    dc: int | None
    roll: D20Roll
    against: Against = UNNAMED
    _success: OverrideLedger = field(default_factory=OverrideLedger, repr=False)
    _failure: OverrideLedger = field(default_factory=OverrideLedger, repr=False)

    def succeed(self, reason: str) -> None:
        """Declare a success, whatever was rolled and whoever declared a
        failure (`docs/questions.md` #49)."""
        self._success.claim("ctx.succeed()", reason)

    def fail(self, reason: str) -> None:
        """Declare a failure, whatever was rolled: "you automatically fail"."""
        self._failure.claim("ctx.fail()", reason)

    @property
    def succeeded(self) -> bool:
        """Whether it succeeds as it now stands."""
        if self._success.claimed:
            return True
        return not self._failure.claimed and self._made()

    @property
    def failed(self) -> bool:
        """Whether it fails as it now stands."""
        if self._success.claimed:
            return False
        return self._failure.claimed or (self.dc is not None and not self._made())

    def _made(self) -> bool:
        """Whether the roll alone makes the DC."""
        dc = self.dc
        return dc is not None and self.roll.total >= dc

    @property
    def forced_success(self) -> bool:
        """Whether a handler declared a success."""
        return self._success.claimed

    @property
    def forced_failure(self) -> bool:
        """Whether it fails by declaration, which no change to the roll helps:
        a handler declared a failure and none a success."""
        return self._failure.claimed and not self._success.claimed

    @property
    def forced_by(self) -> tuple[str, ...]:
        """Who declared the success, and why."""
        return self._success.reasons

    @property
    def failed_by(self) -> tuple[str, ...]:
        """Who declared the failure, and why."""
        return self._failure.reasons


@_context
class CheckResolvedContext(D20ResolvedContext):
    """`on_check_resolved` — SELF: the owner's ability check is rolled.

    `skill`, `against` and `requires` are `AbilityCheckContext`'s. An
    Initiative roll arrives here too, as a Dexterity check with no `dc`.
    """

    ability: Ability
    skill: str | None = None
    requires: Sense | None = None


@_context
class SaveResolvedContext(D20ResolvedContext):
    """`on_save_resolved` — TARGET: the owner's save against what `against`
    names is rolled.

    A death saving throw arrives here too, with `ability` `None`: a natural 20
    succeeds and a natural 1 fails, whatever the total. `halves_damage` is
    whether a success halves the damage of what forced the save, and
    `damage_share` how much of it the owner takes as the save now stands.
    """

    ability: Ability | None
    halves_damage: bool = False
    _unhurt: OverrideLedger = field(default_factory=OverrideLedger, repr=False)
    _halved: OverrideLedger = field(default_factory=OverrideLedger, repr=False)

    def take_none_on_success(self, reason: str) -> None:
        """Take no damage if this save succeeds, where half is the rule.
        Raises `ValueError` for a save that does not halve damage."""
        self._halves("ctx.take_none_on_success()")
        self._unhurt.claim("ctx.take_none_on_success()", reason)

    def take_half_on_failure(self, reason: str) -> None:
        """Take half the damage if this save fails, where all of it is the
        rule. Raises `ValueError` for a save that does not halve damage."""
        self._halves("ctx.take_half_on_failure()")
        self._halved.claim("ctx.take_half_on_failure()", reason)

    def _halves(self, action: str) -> None:
        if not self.halves_damage:
            raise ValueError(
                f"{action} on a save that does not halve damage; ask "
                "ctx.halves_damage first"
            )

    @property
    def damage_share(self) -> DamageShare | None:
        """How much of the damage the owner takes, or `None` for a save that
        does not halve damage."""
        if not self.halves_damage:
            return None
        if self.succeeded:
            return DamageShare.NONE if self._unhurt.claimed else DamageShare.HALF
        return DamageShare.HALF if self._halved.claimed else DamageShare.ALL

    def _made(self) -> bool:
        if self.ability is None:
            natural = self.roll.natural
            if natural in (NATURAL_ONE, NATURAL_TWENTY):
                return natural == NATURAL_TWENTY
        # Not zero-argument `super()`: see `Context.__init_subclass__`.
        return D20ResolvedContext._made(self)


# --- Casting ----------------------------------------------------------------


@_context
class CastSpellContext(Context):
    """`on_cast_spell` — SELF: the owner casts a spell; then `on_observed_cast`
    — OBSERVER: another creature does.

    `chosen` are the targets it was cast at, and `targets` those no handler
    has taken out.
    """

    caster: Combatant
    spell: Spell
    slot_level: int
    chosen: tuple[Combatant, ...]
    _dropped: TargetLedger = field(default_factory=TargetLedger, repr=False)

    def drop_target(self, target: Combatant, reason: str) -> None:
        """Take `target` out of the spell, which goes on without it. Raises
        `ValueError` for a creature it was not cast at."""
        if not any(target is each for each in self.chosen):
            raise ValueError(f"{target.name} is not a target of {self.spell.name}")
        self._dropped.drop(target, reason)

    @property
    def targets(self) -> tuple[Combatant, ...]:
        """Whom the spell still targets."""
        return tuple(each for each in self.chosen if not self._dropped.holds(each))

    @property
    def dropped_by(self) -> tuple[str, ...]:
        """Who took a target out, and why."""
        return self._dropped.reasons


@_context
class ConcentrationContext(Context):
    """`on_concentration_start` — SELF: the owner begins concentrating.

    `replaced` is what it was concentrating on until now, or `None`.
    """

    creature: Combatant
    spell: Spell
    replaced: Spell | None


@_context
class ConcentrationCheckContext(CreatureTestContext):
    """`on_concentration_check` — SELF: the owner rolls to keep concentrating.

    `damage_taken` is what set the DC. The roll is then handed to
    `on_save_resolved`.
    """

    dc: int
    damage_taken: int


# --- Effects ----------------------------------------------------------------


@_context
class ConditionContext(Context):
    """`on_condition_gained` / `on_condition_lost` — SELF: the owner's condition.

    `condition` is `rules.enums.Condition`, the condition's **name**, not the
    `HookSource` that implements it. Neither hook is vetoable.
    """

    creature: Combatant
    condition: Condition
    _drop: OverrideLedger = field(default_factory=OverrideLedger, repr=False)

    def drop_held(self, reason: str) -> None:
        """Queue the owner dropping whatever it is holding, once this event is
        over (`docs/decisions.md` § w2b)."""
        self._drop.claim("ctx.drop_held()", reason)

    @property
    def drops_held(self) -> bool:
        """True once a handler has queued the drop."""
        return self._drop.claimed

    @property
    def dropped_by(self) -> tuple[str, ...]:
        return self._drop.reasons


@_context
class EffectContext(Context):
    """`on_effect_applied` / `on_effect_expired` — SELF: an effect on the owner."""

    creature: Combatant
    effect: Effect


# --- Movement & resources ---------------------------------------------------


@_context
class MoveContext(Context):
    """`on_move` — SELF: the owner moves along a route the engine resolved.

    `route` is the whole path, not just the destination.
    """

    creature: Combatant
    route: tuple[Cell, ...]
    distance_ft: int


@_context
class LeaveReachContext(Context):
    """`on_leave_reach` — OBSERVER: somebody is leaving the owner's reach, or
    an Opportunity Attack against them was asked for.

    **One five-foot step, not a whole move.** `origin` is the square the mover
    is standing on *now*, and still stands on while the reaction resolves;
    `destination` is the adjacent square it is about to step into
    (`docs/decisions.md` § w0g3).

    `MakeOpportunityAttack` offers it for a creature that takes no step: the two
    are then the one square it stands on, and a handler for a creature that
    leaves compares them (`docs/decisions.md` § w4m).
    """

    creature: Combatant
    mover: Combatant
    origin: Cell
    destination: Cell


@_context
class EnterRadiusContext(Context):
    """`on_enter_radius` — OBSERVER: `mover` has come within the `radius_ft` of
    the source whose handler this is, by its own movement or any other.

    It is above 0 hit points and stands on the square that brought it there;
    `origin` is the one it came from. A creature the owner moves up to has not
    entered.
    """

    creature: Combatant
    mover: Combatant
    origin: Cell


@_context
class ActionContext(Context):
    """`on_action` — SELF: the owner is about to take an action, Bonus Action or
    Reaction, and a veto refuses it. `on_action_taken` — SELF, then
    `on_observed_action` — OBSERVER: it has taken it, and neither can be vetoed.

    `action` is the Command's id, or the id of the feature whose handler takes
    it. `kind` is which of the game's actions it is, `None` for one of its own.
    `cost` is what it is paid with, `None` for an action taken as part of
    another. The Attack action is about to be taken before its first attack and
    has been taken after its last. A Command refused is spent all the same
    (`docs/decisions.md` § w3w).

    For a Bonus Action or a Reaction a handler takes, `on_action` comes before
    that handler has said whether it will: only `on_action_taken` says it did.
    One refused is not run, and its cost is kept.
    """

    creature: Combatant
    action: str
    kind: ActionKind | None
    cost: ActionCost | None


@_context
class ResourceSpentContext(Context):
    """`on_resource_spent` — SELF: the owner spent a slot, a rage, a die.

    `resource` is the pool's id (`slot:3`, `rage`, `superiority_die`).
    """

    creature: Combatant
    resource: str
    amount: int
