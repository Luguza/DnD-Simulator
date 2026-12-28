"""The damage resolution order.

**immunity -> flat reductions -> halvings -> resistance -> vulnerability ->
wards -> temporary hit points -> hit points.** Features contribute to a
`MitigationLedger`; this module is the only code that acts on it.

Sources:

- immunity, resistance, vulnerability, temporary hit points, rounding down —
  XPHB Rules Glossary, under each of those names
- adjustments, then Resistance, then Vulnerability — XPHB, "Damage and Healing"
  (`DESIGN.md` § Structural prevention)
- two halvings stacking — XPHB Rules Glossary, "Resistance", the "counts once"
  clause (`docs/decisions.md` § w1e)
- immunity first, flat reductions before halvings, and the proportional spend
  of an untyped adjustment across a mixed-type hit — `docs/decisions.md` § w1e
- a ward after Vulnerability — XPHB, Wizard (Abjurer), "Arcane Ward"; before
  temporary hit points, and a reduction of certain types before one of any —
  `docs/decisions.md` § w3s
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Protocol

from dndsim.core.errors import EngineAssemblyError
from dndsim.core.log import EventLog
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import apply_pending, one_event
from dndsim.engine.dying import damaged_at_zero, dropped_to_zero
from dndsim.engine.observers import observe
from dndsim.hooks.contexts import (
    NO_BYPASS,
    AttackDeclaredContext,
    Bypass,
    DamageBag,
    DamageTakenContext,
    IncomingDamageContext,
    MitigationLedger,
    Reduction,
    Ward,
)
from dndsim.hooks.definitions import (
    ON_DAMAGE_TAKEN,
    ON_INCOMING_DAMAGE,
    ON_OBSERVED_DAMAGE,
)
from dndsim.rules.enums import DamageType

__all__ = [
    "DAMAGE",
    "DamageContexts",
    "FreshDamageContexts",
    "Mitigated",
    "land_damage",
    "mitigate",
    "resolve_damage",
    "roll_damage",
]


DAMAGE: Final = "damage"
"""`(DAMAGE, attacker, defender, taken)`, at every level: what an instance of
damage came to after every defence, `attacker` `None` when nothing dealt it.
Written only when `resolve_damage()` is handed a log (`docs/decisions.md`
§ w2c)."""


class DamageContexts(Protocol):
    """Where the two contexts of a damage event come from (`docs/decisions.md`
    § w0i)."""

    def incoming(
        self,
        *,
        defender: Creature,
        attacker: Creature | None,
        amounts: Mapping[DamageType, int],
        attack: AttackDeclaredContext | None,
        is_hit: bool,
    ) -> IncomingDamageContext: ...

    def taken(
        self,
        *,
        defender: Creature,
        attacker: Creature | None,
        amount: int,
        damage_types: frozenset[DamageType],
    ) -> DamageTakenContext: ...


class FreshDamageContexts:
    """Allocate both, every hit. The default."""

    __slots__ = ()

    def incoming(
        self,
        *,
        defender: Creature,
        attacker: Creature | None,
        amounts: Mapping[DamageType, int],
        attack: AttackDeclaredContext | None,
        is_hit: bool,
    ) -> IncomingDamageContext:
        return IncomingDamageContext(
            defender=defender,
            attacker=attacker,
            amounts=amounts,
            attack=attack,
            is_hit=is_hit,
        )

    def taken(
        self,
        *,
        defender: Creature,
        attacker: Creature | None,
        amount: int,
        damage_types: frozenset[DamageType],
    ) -> DamageTakenContext:
        return DamageTakenContext(
            defender=defender,
            attacker=attacker,
            amount=amount,
            damage_types=damage_types,
        )


FRESH_DAMAGE: Final[DamageContexts] = FreshDamageContexts()
"""The default source. Stateless, so one instance serves every caller."""


def roll_damage(bag: DamageBag, *, rng: Rng, critical: bool) -> dict[DamageType, int]:
    """Roll the contributions `bag` collected into an amount per type.

    Applies the crit dice/flat split (DESIGN.md § Structural prevention) and
    resolves `damage_type=None` to the attack's type (`docs/decisions.md`
    § w0f). The doubling is inlined rather than routed through
    `DamagePart.on_crit()` (`docs/decisions.md` § w0i), as a second throw of
    the same dice; a bag a handler
    changed is rolled as a `DamageThrow`, which draws the same dice in the same
    order (§ w3s).
    """
    if bag._altered:
        return bag.throw(rng, critical=critical).amounts()
    base_type = bag._type
    amounts: dict[DamageType, int] = {}
    get = amounts.get
    # A bag nothing altered has only parts that double and are not multiplied.
    for part in bag._parts:
        dice, amount, own_type, _, _, _ = part
        if dice is not None:
            amount += dice.roll(rng)
            if critical:
                amount += dice.roll(rng)
        damage_type = own_type or base_type
        if damage_type is None:
            raise EngineAssemblyError(f"{part} has no damage type to inherit")
        amounts[damage_type] = get(damage_type, 0) + amount
    return amounts


@dataclass(frozen=True, slots=True)
class Mitigated:
    """What the resolution order made of an instance of damage.

    `amounts` is the per-type picture once every step has run; `total` is its
    sum, floored at zero.
    """

    amounts: Mapping[DamageType, int]
    total: int

    @property
    def types(self) -> frozenset[DamageType]:
        """The types that got through, for the log and the hooks.

        An untyped step can empty a type out of this set, not just immunity
        (`docs/decisions.md` § w1e).
        """
        return _dealt(self.amounts)


def _dealt(amounts: Mapping[DamageType, int]) -> frozenset[DamageType]:
    return frozenset([t for t, amount in amounts.items() if amount > 0])


def _apportion(amounts: Mapping[DamageType, int], target: int) -> dict[DamageType, int]:
    """Spread `target` over the types in proportion, by Jefferson's method.

    Each point goes to the type maximising `amount / (points held + 1)`, ties by
    the larger component then the type's name (`docs/decisions.md` § w1e).
    """
    if target <= 0:
        return dict.fromkeys(amounts, 0)
    if len(amounts) == 1:
        return {damage_type: target for damage_type in amounts}
    order = sorted(amounts.items(), key=lambda item: (-item[1], item[0].value))
    shares = dict.fromkeys(amounts, 0)
    for _ in range(target):
        best_type, best_amount = order[0]
        best_divisor = shares[best_type] + 1
        for damage_type, amount in order[1:]:
            divisor = shares[damage_type] + 1
            if amount * best_divisor > best_amount * divisor:
                best_type, best_amount, best_divisor = damage_type, amount, divisor
        shares[best_type] += 1
    return shares


def _breadth(reduction: Reduction) -> int:
    """How many damage types a reduction reaches."""
    return len(DamageType if reduction.types is None else reduction.types)


def _undefended(amounts: Mapping[DamageType, int]) -> int:
    """What `amounts` come to when no defence was recorded. The clamp is not
    the identity there either (`docs/decisions.md` § w0i)."""
    total = sum(amounts.values())
    return total if total > 0 else 0


def mitigate(
    amounts: Mapping[DamageType, int],
    ledger: MitigationLedger,
    *,
    rng: Rng,
    bypass: Bypass = NO_BYPASS,
) -> Mitigated:
    """Run the resolution order over what the victim's handlers recorded, as
    far as the wards, less the defences `bypass` says the damage ignores.

    Pure: it reads a ledger and returns numbers, touching no creature.

    **A reduction's dice are drawn from `rng`**, which must be the generator
    the damage itself was rolled from.
    """
    if ledger.untouched:
        return Mitigated(amounts=amounts, total=_undefended(amounts))

    surviving = {
        damage_type: amount
        for damage_type, amount in amounts.items()
        if damage_type not in ledger.immunities or damage_type in bypass.immunity
    }
    # The fewer types a reduction is limited to the earlier it is spent, so
    # that one of any type does not eat what a limited one could have.
    untyped = 0
    for reduction in sorted(ledger.reductions, key=_breadth):
        amount = 0 if reduction.dice is None else reduction.dice.roll(rng)
        amount += reduction.flat
        if reduction.types is None:
            untyped += amount
            continue
        within = {t: n for t, n in surviving.items() if t in reduction.types}
        if within:
            surviving |= _apportion(within, sum(within.values()) - amount)
    total = sum(surviving.values())

    adjusted = total - untyped
    if adjusted < 0:
        adjusted = 0  # before the halvings, because -7 // 2 is -4
    for _ in ledger.halvings:
        adjusted //= 2
    if adjusted != total:
        surviving = _apportion(surviving, adjusted)

    landed: dict[DamageType, int] = {}
    for damage_type, amount in surviving.items():
        if damage_type in ledger.resistances and damage_type not in bypass.resistance:
            amount //= 2
        if damage_type in ledger.vulnerabilities:
            amount *= 2
        landed[damage_type] = amount
    total = sum(landed.values())
    return Mitigated(amounts=landed, total=total if total > 0 else 0)


def resolve_damage(
    defender: Creature,
    amounts: Mapping[DamageType, int],
    *,
    rng: Rng,
    attacker: Creature | None = None,
    contexts: DamageContexts = FRESH_DAMAGE,
    halved_by: str | None = None,
    critical: bool = False,
    attack: AttackDeclaredContext | None = None,
    is_hit: bool = False,
    bypass: Bypass = NO_BYPASS,
    log: EventLog | None = None,
) -> int:
    """`land_damage()` as an event of its own: what handlers ask for in it is
    resolved before this returns, unless a wider event is open."""
    with one_event(defender):
        return land_damage(
            defender,
            amounts,
            rng=rng,
            attacker=attacker,
            contexts=contexts,
            halved_by=halved_by,
            critical=critical,
            attack=attack,
            is_hit=is_hit,
            bypass=bypass,
            log=log,
        )


def land_damage(
    defender: Creature,
    amounts: Mapping[DamageType, int],
    *,
    rng: Rng,
    attacker: Creature | None = None,
    contexts: DamageContexts = FRESH_DAMAGE,
    halved_by: str | None = None,
    critical: bool = False,
    attack: AttackDeclaredContext | None = None,
    is_hit: bool = False,
    bypass: Bypass = NO_BYPASS,
    log: EventLog | None = None,
) -> int:
    """Deal damage to `defender` and return what it came to after every
    defence, what a ward absorbed included. For a caller that holds an event
    open.

    A veto from an `EARLY` or `FINAL` handler stops the whole event: nothing is
    spent and the return is zero. `on_damage_taken` does not fire when nothing
    landed or a ward absorbed it all, but does fire for a hit temporary hit
    points absorbed whole (`docs/decisions.md` § w0g2, § w3s).

    `halved_by` is a halving the caller supplies, as the reason it is halved;
    it runs in the halvings step with every other halving (`docs/decisions.md`
    § w1g).

    `critical` is whether the damage is a Critical Hit's (XPHB, "Dropping to 0
    Hit Points" -> Damage at 0 Hit Points; `docs/decisions.md` § w1j).
    `attack` and `is_hit` are `IncomingDamageContext`'s. `bypass` is the
    defences the damage ignores.

    `log`, when given, is written a `DAMAGE` record of the total after every
    defence, temporary hit points included, whenever that total is above zero.
    """
    began = 0 if log is None else log.mark()
    listened = defender.dispatcher.listened
    follow_ups = defender.effects.follow_ups
    landing = amounts
    wards: Sequence[Ward] = ()
    if (
        ON_INCOMING_DAMAGE in listened
        or halved_by is not None
        or (follow_ups is not None and ON_OBSERVED_DAMAGE in follow_ups.observed)
    ):
        incoming = contexts.incoming(
            defender=defender,
            attacker=attacker,
            amounts=amounts,
            attack=attack,
            is_hit=is_hit,
        )
        if halved_by is not None:
            # Stamped, because a ledger mutator refuses an unattributed change;
            # seeded before the dispatch, so handlers read the ledger that is
            # applied.
            incoming.stamp("engine.damage", None)
            incoming.halve(halved_by)
            incoming.stamp(None, None)
        defender.dispatch(ON_INCOMING_DAMAGE, incoming)
        if follow_ups is not None and follow_ups.observed:
            observe(ON_OBSERVED_DAMAGE, incoming, defender)
        if incoming._pending:
            apply_pending(incoming, defender, attacker)
        if incoming.vetoed:
            incoming.close()
            return 0
        ledger = incoming.mitigation
        mitigated = mitigate(amounts, ledger, rng=rng, bypass=bypass)
        incoming.close()
        landing, total = mitigated.amounts, mitigated.total
        wards = ledger._wards
    else:
        # Nobody to hand the context to, so no defence (`docs/decisions.md` § w3x).
        total = _undefended(amounts)
    # The total is settled: what the damage leads to had no hand in it.
    decided = 0 if log is None else log.mark()

    if not total:
        return 0
    taking = total
    if wards:
        for ward in wards:
            taking -= ward.absorb(taking)
        if not taking:
            if log is not None:
                _write_damage(log, attacker, defender, total, (began, decided))
            return total
    if defender.temp_hp:
        absorbed = min(defender.temp_hp, taking)
        defender.temp_hp -= absorbed
        landed = taking - absorbed
    else:
        landed = taking
    hp = defender.hp
    if not hp:
        if landed:
            damaged_at_zero(defender, landed, critical=critical)
    elif landed:
        hp -= landed
        if hp > 0:
            defender.hp = hp
        else:
            defender.hp = 0
            dropped_to_zero(defender, attacker=attacker, overflow=-hp)
    if log is not None:
        _write_damage(log, attacker, defender, total, (began, decided))

    if ON_DAMAGE_TAKEN in listened:
        taken = contexts.taken(
            defender=defender,
            attacker=attacker,
            amount=taking,
            damage_types=_dealt(landing),
        )
        defender.dispatch(ON_DAMAGE_TAKEN, taken)
        if taken._pending:
            apply_pending(taken, defender, attacker)
        taken.close()
    return total


def _write_damage(
    log: EventLog,
    attacker: Creature | None,
    defender: Creature,
    total: int,
    span: tuple[int, int],
) -> None:
    log.credit(
        (DAMAGE, None if attacker is None else attacker.name, defender.name, total),
        *span,
    )
