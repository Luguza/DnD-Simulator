"""`Perturbation`, what a buff or debuff does to the attack mathematics, as
data a feature declares (DESIGN.md § The perturbation vocabulary is closed and
CI-guarded; `docs/decisions.md` § w3f)."""

from collections.abc import Callable
from dataclasses import dataclass, fields, replace
from typing import Any, Final, TypeAlias, TypeVar

from dndsim.apl.schema import ROOTS
from dndsim.core.timeline import Duration
from dndsim.hooks.contexts import Amount
from dndsim.rules.enums import Ability, DamageType, SaveRepeat

__all__ = [
    "DEFENSIVE_KEYS",
    "OFFENSIVE_KEYS",
    "STRUCTURAL_FIELDS",
    "DamageTaken",
    "Halved",
    "Minus",
    "Perturbation",
    "Quantity",
    "Read",
    "Reduced",
    "Resistance",
    "Save",
]

OFFENSIVE_KEYS: Final = (
    "to_hit",
    "advantage",
    "damage_per_hit",
    "extra_attacks",
    "crit_range",
)
"""The perturbation keys that say how the creature attacks."""

DEFENSIVE_KEYS: Final = (
    "target_ac",
    "target_save",
    "advantage_against",
    "their_disadvantage",
    "damage_taken",
    "action_denied",
    "speed",
)
"""The perturbation keys that say how it is attacked, and what it may do."""

STRUCTURAL_FIELDS: Final = (
    "targets",
    "max_targets",
    "duration",
    "concentration",
    "save",
    "repeat",
    "ends_on_damage",
)
"""The fields any profile may set, which perturb nothing."""

_T = TypeVar("_T")

Read: TypeAlias = Callable[[Any], _T]
"""A value read off the feature that declares the profile, for one that
scales: `lambda rage: rage.bonus`."""


@dataclass(frozen=True, slots=True)
class Minus:
    """Dice taken away instead of added: Bane's "subtracts 1d4"."""

    amount: Amount


Quantity: TypeAlias = int | Amount | Minus
"""What is added to a number, or taken from it. In `damage_per_hit` the dice
double on a Critical Hit and the flat part does not."""


@dataclass(frozen=True, slots=True)
class Resistance:
    """Resistance to damage of `types`, every type unless given; never none."""

    types: frozenset[DamageType] = frozenset(DamageType)

    def __post_init__(self) -> None:
        if not self.types:
            raise ValueError("a Resistance to no damage type changes nothing")


@dataclass(frozen=True, slots=True)
class Halved:
    """Damage halved apart from Resistance, as Uncanny Dodge does."""


@dataclass(frozen=True, slots=True)
class Reduced:
    """Each hit's damage of `types`, every type unless given and never none,
    less `amount`."""

    amount: Amount
    types: frozenset[DamageType] = frozenset(DamageType)

    def __post_init__(self) -> None:
        if not self.types:
            raise ValueError("a reduction of no damage type changes nothing")


DamageTaken: TypeAlias = Resistance | Halved | Reduced


@dataclass(frozen=True, slots=True)
class Save:
    """The saving throw that keeps the effect off a creature. `dc` is the
    feature's own, or `None` for its owner's spell save DC."""

    ability: Ability
    dc: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Perturbation:
    """What an effect changes on each creature it is applied to, here "the
    creature", and the fixed facts of who, how long and how it ends.

    Raises `ValueError` for a profile that changes nothing, a `repeat` with no
    `save`, a `targets` under no root of the policy language, and a number no
    rule can mean.
    """

    to_hit: Quantity | Read[Quantity] | None = None
    """Added to the creature's attack rolls."""

    advantage: bool = False
    """The creature's attack rolls have Advantage."""

    damage_per_hit: Quantity | Read[Quantity] | None = None
    """Added to the damage of each hit the creature makes."""

    extra_attacks: int | Read[int] | None = None
    """Attacks the creature makes each turn beyond those it had."""

    crit_range: int | Read[int] | None = None
    """The lowest d20 that is a Critical Hit for the creature."""

    target_ac: Quantity | Read[Quantity] | None = None
    """Added to the creature's Armor Class."""

    target_save: Quantity | Read[Quantity] | None = None
    """Added to the creature's saving throws."""

    advantage_against: bool = False
    """Attack rolls against the creature have Advantage."""

    their_disadvantage: bool = False
    """The enemies' attack rolls have Disadvantage: those the creature makes
    when it is an enemy, those made against it when it is not."""

    damage_taken: DamageTaken | Read[DamageTaken] | None = None
    """What the creature takes less of."""

    action_denied: bool = False
    """The creature takes no actions."""

    speed: int | Read[int] | None = None
    """The feet of Speed the creature is left with."""

    targets: str = "self"
    """The creatures it is applied to, from a root of the policy language."""

    max_targets: int | Read[int] | None = None
    """At most how many of `targets`; `None` for all of them."""

    duration: Duration | Read[Duration] | None = None
    """How long it lasts at most; `None` when it is over with the event it
    answers."""

    concentration: bool = False
    """It lasts no longer than its caster's Concentration."""

    save: Save | Read[Save] | None = None
    """What a creature rolls to escape it; `None` when it always lands."""

    repeat: SaveRepeat | None = None
    """When `save` is rolled again to end it."""

    ends_on_damage: bool = False
    """It ends on a creature that takes damage."""

    def __post_init__(self) -> None:
        if not self.keys():
            raise ValueError(
                "a Perturbation with no perturbation key changes nothing; an "
                "effect that does not fit the vocabulary declares no profile"
            )
        if self.repeat is not None and self.save is None:
            raise ValueError("repeat= says when save= is rolled again; there is none")
        if self.targets.split(".", 1)[0] not in ROOTS:
            raise ValueError(
                f"targets={self.targets!r} starts with none of {sorted(ROOTS)}"
            )
        for key in ("to_hit", "damage_per_hit", "target_ac", "target_save"):
            if getattr(self, key) == 0:
                raise ValueError(f"{key}=0 changes nothing")
        _within("extra_attacks", self.extra_attacks, 1)
        _within("crit_range", self.crit_range, 2, 19)
        _within("speed", self.speed, 0)
        _within("max_targets", self.max_targets, 1)

    def keys(self) -> tuple[str, ...]:
        """The perturbation keys this profile sets, offensive first."""
        return tuple(
            key
            for key in (*OFFENSIVE_KEYS, *DEFENSIVE_KEYS)
            if (value := getattr(self, key)) is not None and value is not False
        )

    def of(self, feature: Any) -> "Perturbation":
        """This profile with every `Read` replaced by what it reads off
        `feature`, and checked again."""
        read = {
            field.name: value(feature)
            for field in fields(self)
            if callable(value := getattr(self, field.name))
        }
        return replace(self, **read)


def _within(key: str, value: object, low: int, high: int | None = None) -> None:
    """Refuse a number outside `low` to `high`; a `Read` is checked once read."""
    if isinstance(value, int) and (value < low or (high is not None and value > high)):
        bounds = f"at least {low}" if high is None else f"{low} to {high}"
        raise ValueError(f"{key}= is {bounds}, got {value}")
