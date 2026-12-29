"""A trial's fight read back off its log: every attack with what the feature
had in play as it was rolled, and how long each use of it lasted."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from trial import (
    ALLY,
    ATTACK_OPEN,
    EFFECT_GIVEN,
    FOE,
    OURS,
    OWNER,
    SAVE_OPEN,
    TURN_OPEN,
)

from dndsim.core.log import CreditedRecord, EventLog
from dndsim.creatures.effects import EFFECT_APPLIED, EFFECT_ENDED
from dndsim.engine.attack import ATTACK, ATTACK_ROLL
from dndsim.engine.damage import DAMAGE
from dndsim.engine.healing import HEAL
from dndsim.engine.saves import SAVE
from dndsim.engine.turn import TURN_START
from dndsim.rules.enums import Outcome, SaveOutcome

__all__ = ["Fight", "Slot", "Span", "Turn"]


@dataclass(slots=True)
class Slot:
    """One attack, or one save the routine forced: its damage, whether it hit
    or the save failed, who held one of the feature's effects as it was declared
    or rolled, who held one of what is `beside` it,
    and whether the feature had a hand in it."""

    held: frozenset[str]
    beside: frozenset[str]
    damage: int = 0
    landed: bool = False
    critical: bool = False
    credited: bool = False
    roll: tuple[int, int] | None = None
    """The d20 as first thrown, and its total; no d20, 0, for a save."""


@dataclass(slots=True)
class Turn:
    """One turn: whose, who held an effect of the feature's and of what is
    `beside` it once it was open, and its attacks by attacker and defender, in
    order."""

    round: int
    creature: str
    held: frozenset[str] = frozenset()
    beside: frozenset[str] = frozenset()
    beside_before: frozenset[str] = frozenset()
    """The same before the saves its start repeats."""
    slots: dict[tuple[str, str], list[Slot]] = field(default_factory=dict)


@dataclass(slots=True)
class Span:
    """One use on `creature`, on turn `turn`: how many attacks against it that
    turn still had, and how many turns then opened with it held: its own, and
    anybody else's.

    A use while the last one still holds is `sure` to hold as it begins, and
    its time runs from turn `since`, which is the last one's if the creature
    saved against it. `until` is the turn the next use began on. `beside`
    is who held an effect of what is beside the feature as it began."""

    creature: str
    turn: int
    saved: bool
    since: int
    beside: frozenset[str] = frozenset()
    sure: bool = False
    held: bool = False
    rest: int = 0
    turns: int = 0
    others: int = 0
    until: int | None = None


class Fight:
    """A fight's log, read. `known` are the effects, and what saves are
    against, that are not the feature's, `None` for a fight it is not in;
    `routine` is the sides, as `set_stage()` takes them, made to save; and
    `feature_id` is what its handlers
    are credited as."""

    def __init__(
        self,
        log: EventLog,
        feature_id: str,
        known: frozenset[str] | None,
        *,
        routine: frozenset[str],
    ) -> None:
        self.turns: list[Turn] = []
        self.sums: Counter[str] = Counter()
        self.spans: list[Span] = []
        self.names: set[str] = set()
        self.saves: list[tuple[str, Any, Any, bool]] = []
        self._id = feature_id
        self._known = known
        self._routine = routine
        self._held: Counter[str] = Counter()
        self._beside: Counter[str] = Counter()
        self.ever_beside: set[str] = set()
        """Who ever held an effect of what is beside the feature."""
        self.credits: set[str] = set()
        """Whose handlers had a hand in the owner's attacks."""
        self._given: Counter[tuple[str, str]] = Counter()
        self._latest: dict[str, Span] = {}
        self._against: str | None = None
        self._rolled: Slot | None = None
        self._thrown = False
        readers: dict[object, Callable[..., None]] = {
            ATTACK: self._attack,
            ATTACK_OPEN: self._attack_open,
            ATTACK_ROLL: self._attack_roll,
            DAMAGE: self._damage,
            EFFECT_APPLIED: self._effect_applied,
            EFFECT_GIVEN: self._effect_given,
            EFFECT_ENDED: self._effect_ended,
            HEAL: self._heal,
            SAVE: self._save,
            SAVE_OPEN: self._save_open,
            TURN_OPEN: self._turn_open,
            TURN_START: self._turn_start,
        }
        for record in log:
            reader = readers.get(record[0])
            if reader is not None:
                assert isinstance(record, CreditedRecord)
                reader(*record[1:], by=record.by)
        for name in {span.creature for span in self.spans}:
            uses = [span for span in self.spans if span.creature == name]
            for span, following in pairwise(uses):
                span.until = following.turn
        self.renewed = frozenset(span.creature for span in self.spans if span.sure)
        """Who had a use made on them while the last one still held."""

    def _others(self, name: str) -> bool:
        return self._known is None or name in self._known

    def _new_slot(self) -> Slot:
        return Slot(_holders(self._held), _holders(self._beside))

    def _slot(self, pair: tuple[str, str], slot: Slot) -> Slot:
        self.turns[-1].slots.setdefault(pair, []).append(slot)
        span = self._latest.get(pair[1])
        if span is not None and span.turn == len(self.turns) - 1:
            span.rest += 1
        return slot

    def _turn_start(self, number: int, name: str, *, by: Any) -> None:
        before = _holders(self._beside)
        self.turns.append(Turn(number, name, beside_before=before))

    def _turn_open(self, name: str, *, by: Any) -> None:
        turn = self.turns[-1]
        held = turn.held = _holders(self._held)
        turn.beside = _holders(self._beside)
        for each in held:
            if each == name:
                self._latest[each].turns += 1
            else:
                self._latest[each].others += 1

    def _effect_applied(self, name: str, effect: str, *, by: Any) -> None:
        self.names.add(effect)
        if self._others(effect):
            self._beside[name] += 1
            self.ever_beside.add(name)
            return
        if not self._held[name]:
            span = self._latest.get(name)
            here = len(self.turns) - 1
            if span is None or span.held or not span.saved or span.turn != here:
                span = self._begin(name, saved=False)
            span.held = True
        self._held[name] += 1
        self._given[name, effect] += 1

    def _effect_given(self, name: str, effect: str, *, by: Any) -> None:
        # Nothing else on the log tells an effect renewed from one left alone.
        if self._given[name, effect]:
            span, here = self._latest[name], len(self.turns) - 1
            if not (span.sure and span.turn == here):
                span = self._again(name)
            span.since = here

    def _again(self, name: str) -> Span:
        """A use on `name`, which one still holds."""
        since = self._latest[name].since
        span = self._begin(name, saved=False)
        span.held = span.sure = True
        span.since = since
        return span

    def _effect_ended(self, name: str, effect: str, *, by: Any) -> None:
        if self._others(effect):
            self._beside[name] -= 1
        else:
            self._held[name] -= 1
            self._given[name, effect] -= 1

    def _begin(self, name: str, *, saved: bool) -> Span:
        here = len(self.turns) - 1
        span = self._latest[name] = Span(
            name, here, saved, here, _holders(self._beside)
        )
        self.spans.append(span)
        return span

    def _attack_open(self, *, by: Any) -> None:
        self._rolled = self._new_slot()

    def _attack_roll(
        self, a: str, d: str, natural: int, total: int, *_: Any, by: Any
    ) -> None:
        # What the declaration used up helped this attack, and what a hit gives
        # did not; a second record is of the same roll.
        if self._rolled is not None and not self._thrown:
            self._rolled.held |= _holders(self._held)
            self._rolled.beside |= _holders(self._beside)
            self._rolled.roll = natural, total
            self._thrown = True

    def _attack(
        self, a: str, d: str, weapon: str, outcome: Outcome | None, dealt: int, by: Any
    ) -> None:
        slot = self._rolled or self._new_slot()
        self._rolled, self._thrown = None, False
        slot.damage = dealt
        slot.landed = outcome is not None and outcome.is_hit
        slot.critical = outcome is not None and outcome.is_critical
        slot.credited = self._id in by
        self._slot((a, d), slot)
        self._dealt(a, d, dealt)
        if (a, d) == (OWNER, FOE):
            self.credits.update(by)
            self.sums["attacks"] += 1
            self.sums["hits"] += slot.landed
            self.sums["crits"] += slot.critical
        elif (a, d) == (FOE, OWNER):
            self.sums["foe_attacks"] += 1
            self.sums["foe_hits"] += slot.landed

    def _dealt(self, attacker: str | None, defender: str, dealt: int) -> None:
        if defender in OURS:
            self.sums["taken"] += dealt
        elif attacker in OURS:
            self.sums["dealt"] += dealt

    def _damage(self, a: str | None, d: str, dealt: int, *, by: Any) -> None:
        self._dealt(a, d, dealt)
        if self._forced(d) and a == self.turns[-1].creature:
            self.turns[-1].slots[a, d][-1].damage += dealt

    def _forced(self, saver: str) -> bool:
        """Whether a save `saver` rolls now is one the routine forces."""
        active = self.turns[-1].creature
        side = FOE if saver == FOE else OWNER
        return side in self._routine and active == (ALLY if side == FOE else FOE)

    def _save_open(self, against: str | None, *, by: Any) -> None:
        self._against = against
        if against is not None:
            self.names.add(against)

    def _save(
        self, name: str, ability: Any, dc: Any, total: int, outcome: Any, by: Any
    ) -> None:
        failed = outcome is SaveOutcome.FAILURE
        if self._forced(name):
            active = self.turns[-1].creature
            slot = self._new_slot()
            slot.landed, slot.credited = failed, self._id in by
            slot.roll = 0, total
            self._slot((active, name), slot)
            return
        if self._known is None or self._against in self._known:
            return
        self.saves.append((name, ability, dc, failed))
        if not self._held[name]:
            self._begin(name, saved=True)
        # One it makes on its own turn is the effect's repeated save.
        elif self.turns and self.turns[-1].creature != name:
            self._again(name)

    def _heal(self, healer: str | None, name: str, n: int, *, by: Any) -> None:
        if name in OURS:
            self.sums["healed"] += n


def _holders(held: Counter[str]) -> frozenset[str]:
    return frozenset(name for name, count in held.items() if count)
