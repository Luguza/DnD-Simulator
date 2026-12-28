"""The trace renderer: an event log as one readable line per record.

The records' shapes are their writers' (`core/log.py`); a kind this module does
not know is rendered as its kind and fields rather than dropped
(`docs/decisions.md` § w2h).
"""

from collections.abc import Callable, Iterable
from enum import Enum
from typing import Final

from dndsim.core.log import CreditedRecord, Record
from dndsim.creatures.effects import EFFECT_APPLIED, EFFECT_ENDED
from dndsim.creatures.resources import RESOURCE_RESTORED, RESOURCE_SPENT
from dndsim.engine.aftermath import HANDLER_ROLL
from dndsim.engine.attack import ATTACK, ATTACK_ROLL, DAMAGE_ROLL
from dndsim.engine.damage import DAMAGE
from dndsim.engine.dying import DROPPED
from dndsim.engine.encounter import ROUND_END, ROUND_START
from dndsim.engine.healing import HEAL
from dndsim.engine.saves import SAVE
from dndsim.engine.turn import DEATH_SAVE, INITIATIVE, TURN_END, TURN_START
from dndsim.reporting.result import SeedResult

__all__ = ["render_trace"]


def render_trace(records: Iterable[Record], result: SeedResult) -> str:
    """Every record in `records`, one line each, in order, with the handlers a
    `FULL` log credits it to in brackets, then a line for
    `result`: its rounds, its damage and its winning side, or that no side
    won."""
    lines = "".join(_line(record) + "\n" for record in records)
    outcome = "no side won" if result.winner is None else f"{result.winner} won"
    return lines + f"{result.rounds} rounds, {result.damage} damage, {outcome}\n"


def _line(record: Record) -> str:
    kind, *fields = record
    render = _RENDER.get(str(kind))
    if render is None:
        line = f"{kind}: " + ", ".join(_word(field) for field in fields)
    else:
        line = render(*fields)
    by = record.by if isinstance(record, CreditedRecord) else ()
    # A handler's own roll names it already.
    named = [source for source in by if source not in fields]
    return f"{line} [{', '.join(named)}]" if named else line


def _word(value: object) -> str:
    if isinstance(value, Enum):
        return value.name.lower().replace("_", " ")
    return str(value)


def _attack(
    attacker: str, defender: str, weapon: str, outcome: object, dealt: int
) -> str:
    if outcome is None:
        return f"    {attacker}'s attack on {defender} with {weapon} is vetoed"
    return (
        f"    {attacker} attacks {defender} with {weapon}: {_word(outcome)}, "
        f"{dealt} damage"
    )


def _attack_roll(
    attacker: str,
    defender: str,
    natural: int,
    total: int,
    advantage: bool,
    disadvantage: bool,
) -> str:
    edge = (
        " with advantage and disadvantage"
        if advantage and disadvantage
        else " with advantage"
        if advantage
        else " with disadvantage"
        if disadvantage
        else ""
    )
    return f"    {attacker} rolls {natural} ({total}) to hit {defender}{edge}"


def _damage_roll(
    attacker: str,
    defender: str,
    critical: bool,
    amounts: tuple[tuple[object, int], ...],
) -> str:
    parts = ", ".join(f"{amount} {_word(kind)}" for kind, amount in amounts)
    crit = " (critical)" if critical else ""
    return f"    {attacker} rolls damage against {defender}: {parts or 'none'}{crit}"


def _damage(attacker: str | None, defender: str, taken: int) -> str:
    source = "" if attacker is None else f" from {attacker}"
    return f"    {defender} takes {taken} damage{source}"


def _dropped(attacker: str | None, creature: str, dead: bool) -> str:
    fate = "dies" if dead else "drops to 0 hit points"
    return f"    {creature} {fate}" + ("" if attacker is None else f" ({attacker})")


def _heal(healer: str | None, creature: str, regained: int) -> str:
    source = "" if healer is None else f" from {healer}"
    return f"    {creature} regains {regained} hit points{source}"


def _save(creature: str, ability: object, dc: int, total: int, outcome: object) -> str:
    return (
        f"    {creature} makes a {_word(ability)} save against DC {dc}: "
        f"{total}, {_word(outcome)}"
    )


def _death_save(creature: str, natural: int, successes: int, failures: int) -> str:
    return (
        f"    {creature} rolls {natural} on a death save: {successes} successes, "
        f"{failures} failures"
    )


_RENDER: Final[dict[str, Callable[..., str]]] = {
    ROUND_START: lambda number: f"Round {number}",
    ROUND_END: lambda number: f"End of round {number}",
    INITIATIVE: lambda creature, natural, total, _tiebreak: (
        f"{creature} rolls {natural} ({total}) for initiative"
    ),
    TURN_START: lambda _round, creature: f"  {creature}'s turn",
    TURN_END: lambda _round, creature: f"  {creature} ends its turn",
    ATTACK: _attack,
    ATTACK_ROLL: _attack_roll,
    DAMAGE_ROLL: _damage_roll,
    DAMAGE: _damage,
    DROPPED: _dropped,
    HEAL: _heal,
    SAVE: _save,
    DEATH_SAVE: _death_save,
    EFFECT_APPLIED: lambda creature, effect: f"    {creature} gains {effect}",
    EFFECT_ENDED: lambda creature, effect: f"    {creature} loses {effect}",
    RESOURCE_SPENT: lambda creature, resource, amount: (
        f"    {creature} spends {amount} {resource}"
    ),
    RESOURCE_RESTORED: lambda creature, resource, amount: (
        f"    {creature} regains {amount} {resource}"
    ),
    HANDLER_ROLL: lambda source, dice, total: f"    {source} rolls {dice}: {total}",
}
