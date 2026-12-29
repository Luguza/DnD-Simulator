"""`ActionEconomy` — what a creature still has to spend this turn.

A ledger of an Action, a Bonus Action, a Reaction, a number of feet and the
turn's one object interaction, with no rules about what they buy or when a turn
begins. Spending what is not there
raises `EconomyError`; `can_spend()` and `can_move()` ask for free. The reaction
comes back only in `turn_started()`. While `denied()` answers true no Action,
Bonus Action or Reaction can be spent, whatever is in hand
(`docs/decisions.md` § w2c).

XPHB (2024) "Combat" (Your Turn, Reactions, Movement); `docs/decisions.md`
§ w1a, § w2k.
"""

from collections.abc import Callable, Collection
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from dndsim.core.errors import EconomyError
from dndsim.creatures.stats import Weapon
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["ActionEconomy"]

_ACTION: Final = ActionCost.ACTION
_BONUS_ACTION: Final = ActionCost.BONUS_ACTION

_NAMES: Final = MappingProxyType(
    {
        ActionCost.ACTION: "Action",
        ActionCost.BONUS_ACTION: "Bonus Action",
        ActionCost.REACTION: "Reaction",
    }
)
"""What the rules call each slot, for the errors a caller reads."""


@dataclass(slots=True, eq=False)
class _AttackAction:
    """An Attack action under way: the attacks left in it, and what it has done
    that it may do only once."""

    left: int
    done: set[str]


class ActionEconomy:
    """One creature's unspent Actions, Bonus Actions, Reactions and movement.

    Satisfies the `Economy` protocol (`can_spend`, `spend`). Each slot is a
    count, not a flag, so a grant adds one more (`docs/decisions.md` § w1a).
    The Attack action is a slot opened onto `attacks_per_action` attacks, spent
    one at a time (`docs/decisions.md` § w3u).
    """

    __slots__ = (
        "_attacks_per_action",
        "_barred",
        "_movement",
        "_speed",
        "_started_at",
        "_swaps",
        "_taken",
        "actions",
        "bonus_actions",
        "denied",
        "interactions",
        "light_attack",
        "light_attack_made",
        "light_stowed",
        "reactions",
        "swap_stowed",
    )

    def __init__(
        self,
        *,
        denied: Callable[[], bool] | None = None,
        speed: Callable[[], int] | None = None,
    ) -> None:
        # Reaction in hand and nothing else until `turn_started()`.
        self.denied = denied
        self.actions = 0
        self.bonus_actions = 0
        self.reactions = 1
        # The feet left at the Speed the turn began with, and that Speed; with
        # no `speed` to ask, or before a first turn, the feet left.
        self._movement = 0
        self._speed = speed
        self._started_at: int | None = None
        self.interactions = 0
        self._swaps = 0
        # Whether one of those stowed a weapon, which the object interaction could
        # have done instead.
        self.swap_stowed = False
        # The hand whose Light weapon this turn's Attack action attacked with,
        # -1 once every weapon in hand is another than one it attacked with, for
        # the Light property's extra attack (`docs/decisions.md` § w2k, § w3u).
        self.light_attack: int | None = None
        # That weapon while it is stowed, when `light_attack` says nothing of
        # what that hand holds since.
        self.light_stowed: Weapon | None = None
        # Whether this turn's extra attack is made.
        self.light_attack_made = False
        # How many attacks the Attack action is; the largest a feature gives,
        # since two Extra Attacks do not add up.
        self._attacks_per_action = 1
        # The Attack actions taken with attacks left.
        self._taken: list[_AttackAction] = []
        # One entry per Action in `actions` that some kinds may not use.
        self._barred: list[Collection[ActionKind]] = []

    # -- the `Economy` protocol ------------------------------------------------

    def can_spend(self, cost: ActionCost, kind: ActionKind | None = None) -> bool:
        """Whether one of `cost` is still in hand and may be spent, an Action
        on a `kind` of action. Changes nothing."""
        denied = self.denied
        if denied is not None and denied():
            return False
        if cost is _ACTION:
            if self._barred and kind is not None:
                return self.actions > sum(kind in barred for barred in self._barred)
            return self.actions > 0
        if cost is _BONUS_ACTION:
            return self.bonus_actions > 0
        return self.reactions > 0

    @property
    def plain(self) -> bool:
        """Whether `can_spend(cost)` answers for every use of that cost: no
        Action in hand is barred from a kind, and no Attack action is open."""
        return not self._barred and not self._taken

    def spend(self, cost: ActionCost, kind: ActionKind | None = None) -> None:
        """Spend one of `cost`, or raise if there was none to spend or it may
        not be spent. An Action spent on a `kind` that a barred one allows is
        the barred one."""
        denied = self.denied
        if denied is not None and denied():
            raise EconomyError(
                f"this creature cannot take a {_NAMES[cost]} while it is "
                "Incapacitated: \"You can't take any action, Bonus Action, or "
                'Reaction." Ask `can_spend()` first.'
            )
        if cost is _ACTION:
            if self.actions < 1:
                raise EconomyError(self._nothing_to_spend(cost))
            if self._barred:
                self._spend_barred(kind)
            self.actions -= 1
        elif cost is _BONUS_ACTION:
            if self.bonus_actions < 1:
                raise EconomyError(self._nothing_to_spend(cost))
            self.bonus_actions -= 1
        else:
            if self.reactions < 1:
                raise EconomyError(self._nothing_to_spend(cost))
            self.reactions -= 1

    def _spend_barred(self, kind: ActionKind | None) -> None:
        for index, barred in enumerate(self._barred):
            if kind not in barred:
                del self._barred[index]
                return
        if kind is not None and self.actions <= len(self._barred):
            raise EconomyError(
                f"this creature's only Action left may not be used to take the "
                f"{kind.value} action. Ask `can_spend()` first."
            )

    # -- the Attack action ------------------------------------------------------

    @property
    def attacks_per_action(self) -> int:
        """How many attacks the Attack action is; `allow_attacks()` raises it."""
        return self._attacks_per_action

    @property
    def attacks(self) -> int:
        """Attacks left in the Attack actions already taken."""
        return sum(taken.left for taken in self._taken)

    def can_attack(self, count: int = 1, *, once: tuple[str, ...] = ()) -> bool:
        """Whether an Attack action already taken has `count` attacks left, or
        one can be taken now for as many. One that did any of `once` already
        does not count. Changes nothing."""
        if self._taken and self._open(count, once) is not None:
            denied = self.denied
            return denied is None or not denied()
        return self._attacks_per_action >= count and self.can_spend(
            _ACTION, ActionKind.ATTACK
        )

    def attack(self, count: int = 1, *, once: tuple[str, ...] = ()) -> set[str]:
        """Spend `count` attacks of one Attack action, the first taken that has
        them, or a new one; raise if none can be taken. That action has then
        done each of `once`. Returns the live set of what it has done."""
        taken = self._open(count, once)
        if taken is None:
            if self._attacks_per_action < count:
                raise EconomyError(
                    f"{count} attacks are more than this creature's Attack action "
                    f"is, which is {self._attacks_per_action}. Ask `can_attack()` "
                    "first."
                )
            self.spend(_ACTION, ActionKind.ATTACK)
            taken = _AttackAction(self._attacks_per_action, set())
            self._taken.append(taken)
        elif self.denied is not None and self.denied():
            raise EconomyError(
                "this creature cannot attack while it is Incapacitated. Ask "
                "`can_attack()` first."
            )
        taken.left -= count
        taken.done.update(once)
        if not taken.left:
            self._taken.remove(taken)
        return taken.done

    def _open(self, count: int, once: tuple[str, ...]) -> "_AttackAction | None":
        for taken in self._taken:
            if taken.left >= count and taken.done.isdisjoint(once):
                return taken
        return None

    def underway(self, done: set[str]) -> bool:
        """Whether the Attack action whose `attack()` returned `done` has
        attacks left."""
        return any(taken.done is done for taken in self._taken)

    def call_off(self, done: set[str]) -> None:
        """Lose the attacks left in the Attack action whose `attack()`
        returned `done`."""
        self._taken = [taken for taken in self._taken if taken.done is not done]

    def abandon_attacks(self) -> int:
        """Lose the attacks left in every Attack action, and return how many
        such actions there were."""
        count = len(self._taken)
        self._taken.clear()
        return count

    def allow_attacks(self, count: int) -> None:
        """Make the Attack action `count` attacks, unless it is more already."""
        self._attacks_per_action = max(self._attacks_per_action, count)

    # -- what features and the turn loop do to it ------------------------------

    def grant(
        self,
        cost: ActionCost,
        count: int = 1,
        *,
        barred: Collection[ActionKind] = (),
    ) -> None:
        """Hand the creature `count` more of an Action, Bonus Action or
        Reaction; an Action that may not be used for the kinds in `barred`."""
        if count < 1:
            raise EconomyError(f"a grant of {count} {_NAMES[cost]}s grants nothing")
        if barred:
            if cost is not _ACTION:
                raise EconomyError(
                    f"only an Action is of a kind; a {_NAMES[cost]} bars nothing"
                )
            self._barred.extend([barred] * count)
        if cost is _ACTION:
            self.actions += count
        elif cost is _BONUS_ACTION:
            self.bonus_actions += count
        else:
            self.reactions += count

    @property
    def movement_ft(self) -> int:
        """Feet of movement left: Speed as it is now, and what was granted,
        less what is already spent; none at Speed 0 (`docs/decisions.md`
        § w3v)."""
        speed, started_at = self._speed, self._started_at
        if speed is None or started_at is None:
            return self._movement
        now = speed()
        if not now:
            return 0
        left = self._movement + now - started_at
        return left if left > 0 else 0

    def can_move(self, distance_ft: int) -> bool:
        """Whether the creature still has that many feet of movement."""
        return distance_ft <= self.movement_ft

    def move(self, distance_ft: int) -> None:
        """Spend feet of movement, or raise if the creature has not got them."""
        if distance_ft < 0:
            raise EconomyError(f"{distance_ft} ft is not a distance to move")
        left = self.movement_ft
        if distance_ft > left:
            raise EconomyError(
                f"moving {distance_ft} ft costs more than the "
                f"{left} ft this creature has left this turn"
            )
        self._movement -= distance_ft

    def grant_movement(self, distance_ft: int) -> None:
        """Add feet of movement."""
        if distance_ft < 1:
            raise EconomyError(f"a grant of {distance_ft} ft grants nothing")
        self._movement += distance_ft

    def can_interact(self) -> bool:
        """Whether the turn's object interaction is still in hand."""
        return self.interactions > 0

    def interact(self) -> None:
        """Spend the turn's object interaction, or raise if it is spent."""
        if self.interactions < 1:
            raise EconomyError(
                "this creature has already interacted with an object this turn; "
                "ask `can_interact()` first"
            )
        self.interactions -= 1

    @property
    def swaps(self) -> int:
        """Weapons this turn's attacks of the Attack action may still equip or
        unequip, one each (`docs/decisions.md` § w3v). Moved by `grant_swap()`
        and `take_swaps()`; none are left over at either end of a turn."""
        return self._swaps

    def grant_swap(self) -> None:
        """Let one more weapon be equipped or unequipped."""
        self._swaps += 1

    def take_swaps(self, count: int) -> None:
        """Equip or unequip `count` weapons, or raise if fewer are left."""
        if count < 0:
            raise EconomyError(f"{count} is not a number of weapons to swap")
        if count > self._swaps:
            raise EconomyError(
                f"equipping or unequipping {count} weapon(s) is more than the "
                f"{self._swaps} this turn's attacks have left; ask `swaps` first"
            )
        self._swaps -= count

    def turn_started(self, movement_ft: int) -> None:
        """The creature's own turn has begun: everything back.

        `movement_ft` is the creature's speed now.
        """
        if movement_ft < 0:
            raise EconomyError(f"a speed of {movement_ft} ft is not a speed")
        self.actions = 1
        self.bonus_actions = 1
        self.reactions = 1
        self._movement = movement_ft
        self._started_at = None if self._speed is None else self._speed()
        self.interactions = 1
        self._swaps = 0
        self.swap_stowed = False
        self.light_attack = None
        self.light_attack_made = False
        self.light_stowed = None
        if self._taken:
            self._taken.clear()
        if self._barred:
            self._barred.clear()

    def turn_ended(self) -> None:
        """The creature's own turn is over, and with it its object interaction
        and what its attacks left to equip or unequip."""
        self.interactions = 0
        self._swaps = 0
        self.swap_stowed = False

    def _nothing_to_spend(self, cost: ActionCost) -> str:
        if cost is ActionCost.REACTION:
            return (
                "this creature has already spent its reaction and has not "
                "started a turn since; a reaction comes back at the start of "
                "each of your own turns, never at the top of a round "
                "(DESIGN.md § Failing loudly). Ask `can_spend()` first."
            )
        return (
            f"this creature has no {_NAMES[cost]} left to spend. Asking is free: "
            "`can_spend()` answers before anything is spent, and the turn loop "
            "offers only what the economy can still pay for."
        )

    def __repr__(self) -> str:
        return (
            f"<economy {self.actions}a {self.bonus_actions}b "
            f"{self.reactions}r {self.movement_ft}ft>"
        )
