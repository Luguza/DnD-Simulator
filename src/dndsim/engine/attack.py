"""The attack resolution order.

**declare -> roll -> advantage -> hit/crit/miss -> damage -> resolved**, the
damage resolved through `engine/damage.py`.

Sources:

- a natural 20 hits and is a Critical Hit, a natural 1 misses — XPHB, "D20
  Tests" -> Attack Rolls, "Rolling 20 or 1" (`rules/constants.py`)
- a Critical Hit below 20 still has to hit — `docs/decisions.md` § w1f
- Finesse — XPHB, "Equipment" -> Weapon Properties, Finesse; taking the better
  modifier is `docs/decisions.md` § w1f
- damage on a miss is rolled without `on_damage_roll` — `docs/decisions.md`
  § w1f
- the ability, range and Thrown — XPHB, "Equipment" -> Weapon Properties,
  Range and Thrown; "Combat" -> Making an Attack; `docs/decisions.md` § w2f2
- long range and close combat — XPHB, "Combat" -> Ranged Attacks, "Ranged
  Attacks in Close Combat"

- the proficiency bonus only with a weapon the attacker is proficient with —
  XPHB, "Equipment" -> Weapon Proficiency; `docs/decisions.md` § w2f
- Heavy's Disadvantage — XPHB, "Equipment" -> Weapon Properties, Heavy
- the Light property's extra attack adds the modifier only when negative —
  XPHB, "Equipment" -> Weapon Properties, Light; `docs/decisions.md` § w2k

What a weapon spends or leaves behind is the Command's, not this function's
(`docs/decisions.md` § w2k).
"""

from collections.abc import Mapping
from typing import Final, NamedTuple, Protocol

from dndsim.core.dice import Dice
from dndsim.core.errors import EngineAssemblyError, FeatureContractError
from dndsim.core.geometry import distance_ft, in_reach
from dndsim.core.log import EventLog
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import apply_pending
from dndsim.creatures.stats import Weapon
from dndsim.engine.d20 import modifier_total
from dndsim.engine.damage import (
    FreshDamageContexts,
    resolve_damage,
    roll_damage,
)
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    AttackResolvedContext,
    AttackRollContext,
    Context,
    DamageBag,
    DamageRollContext,
    DamageTakenContext,
    HitContext,
    IncomingDamageContext,
    MissContext,
    Spell,
)
from dndsim.hooks.definitions import (
    ON_ATTACK_RESOLVED,
    ON_ATTACK_ROLLED,
    ON_DAMAGE_ROLL,
    ON_DECLARE_ATTACK,
    ON_HIT,
    ON_HIT_TAKEN,
    ON_INCOMING_ATTACK_DECLARED,
    ON_MISS,
)
from dndsim.rules.constants import (
    CELL_SIZE_FT,
    HEAVY_MINIMUM_SCORE,
    NATURAL_ONE,
    NATURAL_TWENTY,
)
from dndsim.rules.enums import Ability, DamageType, Outcome, WeaponProperty

__all__ = [
    "ATTACK",
    "ATTACK_ROLL",
    "DAMAGE_ROLL",
    "FRESH",
    "PREVENTED",
    "AttackContexts",
    "AttackResult",
    "FreshContexts",
    "PooledContexts",
    "Trigger",
    "attack_ability",
    "resolve_attack",
    "within_range",
    "within_reach",
]


class AttackResult(NamedTuple):
    """What one attack did: how it resolved, and what the defender lost.

    `outcome` is `None` for an attack an `EARLY` handler vetoed before the roll
    (`docs/decisions.md` § w1f). `damage_dealt` is what the defender took: 0 on
    a miss that dealt no damage, and 0 on a hit that landed on an immunity.
    """

    outcome: Outcome | None
    damage_dealt: int


PREVENTED: Final = AttackResult(None, 0)
"""The result of an attack a handler vetoed. Shared, because it is a constant."""

ATTACK: Final = "attack"
"""`(ATTACK, attacker, defender, weapon, outcome, damage_dealt)`, at every level.

Names rather than objects; `outcome` is `None` for an attack that was vetoed."""

ATTACK_ROLL: Final = "attack_roll"
"""`(ATTACK_ROLL, attacker, defender, natural, total, advantage, disadvantage)`,
at `LogLevel.FULL` only."""

DAMAGE_ROLL: Final = "damage_roll"
"""`(DAMAGE_ROLL, attacker, defender, critical, ((type, amount), ...))`, at
`LogLevel.FULL` only: what `roll_damage()` rolled, before any defence."""


class Trigger(Protocol):
    """The `trigger.*` namespace root, as the engine sees it: told what is being
    offered before a dispatch that carries gated handlers."""

    def bind(self, *, crit: bool = False, damage_estimate: int = 0) -> None: ...


class AttackContexts(Protocol):
    """Where the attack's contexts come from: allocated (`FRESH`) or rebound
    (`PooledContexts`) — DESIGN.md § Levers, `docs/decisions.md` § w0i."""

    def declared(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        ability: Ability,
        ranged: bool,
        attack_action: bool,
        opportunity: bool,
        light: bool,
        spell: Spell | None,
    ) -> AttackDeclaredContext: ...

    def rolled(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        natural: int,
        total: int,
        attack: AttackDeclaredContext,
    ) -> AttackRollContext: ...

    def hit(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> HitContext: ...

    def missed(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> MissContext: ...

    def damage_roll(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        is_critical: bool,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> DamageRollContext: ...

    def resolved(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage_dealt: int,
        attack: AttackDeclaredContext,
    ) -> AttackResolvedContext: ...

    def bag(self) -> DamageBag: ...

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

    def release(self) -> None: ...


class FreshContexts(FreshDamageContexts):
    """Allocate every context, every attack."""

    __slots__ = ()

    def declared(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        ability: Ability,
        ranged: bool,
        attack_action: bool,
        opportunity: bool,
        light: bool,
        spell: Spell | None,
    ) -> AttackDeclaredContext:
        return AttackDeclaredContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            ability=ability,
            ranged=ranged,
            attack_action=attack_action,
            opportunity=opportunity,
            light=light,
            spell=spell,
        )

    def rolled(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        natural: int,
        total: int,
        attack: AttackDeclaredContext,
    ) -> AttackRollContext:
        return AttackRollContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            natural=natural,
            total=total,
            crit_threshold=attacker.crit_threshold,
            attack=attack,
        )

    def hit(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> HitContext:
        return HitContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage=damage,
            attack=attack,
        )

    def missed(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> MissContext:
        return MissContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage=damage,
            attack=attack,
        )

    def damage_roll(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        is_critical: bool,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> DamageRollContext:
        return DamageRollContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            is_critical=is_critical,
            damage=damage,
            attack=attack,
        )

    def resolved(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage_dealt: int,
        attack: AttackDeclaredContext,
    ) -> AttackResolvedContext:
        return AttackResolvedContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage_dealt=damage_dealt,
            attack=attack,
        )

    def bag(self) -> DamageBag:
        return DamageBag()

    def release(self) -> None:
        """Nothing to release: every context this source hands out is its own."""


class PooledContexts:
    """One context of each kind, rebound per attack (DESIGN.md § Levers).

    The constructor's creatures and weapon are placeholders: every attack
    rebinds every field.

    **One pool resolves one attack at a time**: `declared()` raises
    `EngineAssemblyError` on re-entry until `release()`. An attack made from
    inside another one is given a second pool, never this one again
    (`docs/decisions.md` § w1f, § w2c2).
    """

    __slots__ = (
        "_bag",
        "_declared",
        "_hit",
        "_incoming",
        "_live",
        "_missed",
        "_resolved",
        "_roll",
        "_rolled",
        "_taken",
    )

    def __init__(self, attacker: Creature, defender: Creature, weapon: Weapon) -> None:
        fresh = FreshContexts()
        self._live = False
        self._bag = DamageBag()
        self._declared = fresh.declared(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            ability=Ability.STRENGTH,
            ranged=False,
            attack_action=False,
            opportunity=False,
            light=False,
            spell=None,
        )
        self._rolled = fresh.rolled(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            natural=1,
            total=1,
            attack=self._declared,
        )
        self._hit = fresh.hit(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=Outcome.HIT,
            damage=self._bag,
            attack=self._declared,
        )
        self._missed = fresh.missed(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=Outcome.MISS,
            damage=self._bag,
            attack=self._declared,
        )
        self._roll = fresh.damage_roll(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            is_critical=False,
            damage=self._bag,
            attack=self._declared,
        )
        self._resolved = fresh.resolved(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=Outcome.MISS,
            damage_dealt=0,
            attack=self._declared,
        )
        self._incoming = fresh.incoming(
            defender=defender,
            attacker=attacker,
            amounts={},
            attack=None,
            is_hit=False,
        )
        self._taken = fresh.taken(
            defender=defender,
            attacker=attacker,
            amount=0,
            damage_types=frozenset(),
        )

    def declared(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        ability: Ability,
        ranged: bool,
        attack_action: bool,
        opportunity: bool,
        light: bool,
        spell: Spell | None,
    ) -> AttackDeclaredContext:
        if self._live:
            raise EngineAssemblyError(
                f"{attacker.name} began an attack on {defender.name} from inside "
                "another attack sharing this context pool. The outer attack's "
                "contexts are live; rebinding them here would resolve it against "
                "the inner attack's numbers. Give the nested attack its own "
                "PooledContexts — a reaction's is the one its "
                "OpportunityAttacks source holds — or resolve it through FRESH."
            )
        self._live = True
        ctx = self._declared
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            ability=ability,
            ranged=ranged,
            attack_action=attack_action,
            opportunity=opportunity,
            light=light,
            spell=spell,
        )
        return ctx

    def rolled(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        natural: int,
        total: int,
        attack: AttackDeclaredContext,
    ) -> AttackRollContext:
        ctx = self._rolled
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            natural=natural,
            total=total,
            crit_threshold=attacker.crit_threshold,
            attack=attack,
        )
        return ctx

    def hit(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> HitContext:
        ctx = self._hit
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage=damage,
            attack=attack,
        )
        return ctx

    def missed(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> MissContext:
        ctx = self._missed
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage=damage,
            attack=attack,
        )
        return ctx

    def damage_roll(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        is_critical: bool,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> DamageRollContext:
        ctx = self._roll
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            is_critical=is_critical,
            damage=damage,
            attack=attack,
        )
        return ctx

    def resolved(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        outcome: Outcome,
        damage_dealt: int,
        attack: AttackDeclaredContext,
    ) -> AttackResolvedContext:
        ctx = self._resolved
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage_dealt=damage_dealt,
            attack=attack,
        )
        return ctx

    def bag(self) -> DamageBag:
        """The one bag, emptied; the hit, the miss and the damage roll share it."""
        bag = self._bag
        bag.clear()
        return bag

    def incoming(
        self,
        *,
        defender: Creature,
        attacker: Creature | None,
        amounts: Mapping[DamageType, int],
        attack: AttackDeclaredContext | None,
        is_hit: bool,
    ) -> IncomingDamageContext:
        ctx = self._incoming
        ctx.reopen(
            defender=defender,
            attacker=attacker,
            amounts=amounts,
            attack=attack,
            is_hit=is_hit,
        )
        return ctx

    def taken(
        self,
        *,
        defender: Creature,
        attacker: Creature | None,
        amount: int,
        damage_types: frozenset[DamageType],
    ) -> DamageTakenContext:
        ctx = self._taken
        ctx.reopen(
            defender=defender,
            attacker=attacker,
            amount=amount,
            damage_types=damage_types,
        )
        return ctx

    def release(self) -> None:
        """The attack is over; the pool may be entered again.

        `resolve_attack()` calls it on every path it returns by, and not when an
        exception escapes (`docs/decisions.md` § w1f).
        """
        self._live = False


FRESH: Final[AttackContexts] = FreshContexts()
"""The default: allocate. Stateless, so one instance serves every caller."""


def attack_ability(attacker: Creature, weapon: Weapon) -> Ability:
    """Which ability score this attack is made with.

    Strength for a Melee weapon and Dexterity for a Ranged one, or the better
    of the two for a Finesse weapon. A Thrown melee weapon keeps its melee
    ability when thrown (`docs/decisions.md` § w1f, § w2f2).
    """
    if weapon.has(WeaponProperty.FINESSE):
        dexterity = attacker.modifier(Ability.DEXTERITY)
        strength = attacker.modifier(Ability.STRENGTH)
        return Ability.DEXTERITY if dexterity > strength else Ability.STRENGTH
    return Ability.DEXTERITY if weapon.ranged else Ability.STRENGTH


def within_reach(attacker: Creature, defender: Creature, weapon: Weapon) -> bool:
    """Whether `defender` can be hit by `attacker` swinging `weapon`.

    The reach is the weapon being swung's, which is not always the one the
    attacker has equipped, measured between the two footprints through
    `in_reach()` (`docs/decisions.md` § w0g3, § w1d).
    """
    return in_reach(
        attacker.position,
        defender.position,
        weapon.reach_ft,
        origin_size=attacker.size,
        destination_size=defender.size,
    )


def _thrown_or_shot(attacker: Creature, defender: Creature, weapon: Weapon) -> bool:
    """Whether attacking `defender` with `weapon` is a ranged attack: always
    with a Ranged weapon, and with a Thrown melee weapon only at a target out
    of its reach (`docs/decisions.md` § w2f2)."""
    return weapon.ranged or (
        weapon.has(WeaponProperty.THROWN)
        and not within_reach(attacker, defender, weapon)
    )


def _distance(attacker: Creature, defender: Creature) -> int:
    return distance_ft(
        attacker.position,
        defender.position,
        origin_size=attacker.size,
        destination_size=defender.size,
    )


def within_range(attacker: Creature, defender: Creature, weapon: Weapon) -> bool:
    """Whether `attacker` can attack `defender` with `weapon` at all: within its
    reach for a melee attack, within its long range for a ranged one."""
    if not _thrown_or_shot(attacker, defender, weapon):
        return within_reach(attacker, defender, weapon)
    range_ft = weapon.range_ft
    return range_ft is not None and _distance(attacker, defender) <= range_ft[1]


def _ranged_disadvantage(
    attacker: Creature, defender: Creature, weapon: Weapon, world: World | None
) -> str | None:
    """Why a ranged attack has Disadvantage, or `None`.

    Raises `ValueError` past the long range, and `EngineAssemblyError` with no
    `world` to find the enemies close combat asks about.
    """
    range_ft = weapon.range_ft
    distance = _distance(attacker, defender)
    if range_ft is None or distance > range_ft[1]:
        raise ValueError(
            f"{attacker.name} at {attacker.position} cannot reach {defender.name} "
            f"at {defender.position}, {distance} ft away, with {weapon.name}"
        )
    if world is None:
        raise EngineAssemblyError(
            f"{attacker.name} made a ranged attack with {weapon.name} and no "
            "world: close combat asks for the enemies around the attacker, and "
            "skipping the question would drop its Disadvantage. Pass the World."
        )
    for enemy in enemies_of(world, attacker):
        # The flag, not the condition: `engine/` names none (§ w2c).
        if (
            not any(effect.INCAPACITATES for effect in enemy.effects)
            and in_reach(
                attacker.position,
                enemy.position,
                CELL_SIZE_FT,
                origin_size=attacker.size,
                destination_size=enemy.size,
            )
            and enemy.can_see(attacker)
        ):
            return f"ranged attack within 5 feet of {enemy.name}"
    if distance > range_ft[0]:
        return "long range"
    return None


def _too_heavy(attacker: Creature, weapon: Weapon) -> bool:
    """Whether `weapon` is Heavy and `attacker`'s score is below what the
    property asks: Strength for a Melee weapon, Dexterity for a Ranged one."""
    if WeaponProperty.HEAVY not in weapon.properties:
        return False
    ability = Ability.DEXTERITY if weapon.ranged else Ability.STRENGTH
    return attacker.stats.abilities[ability] < HEAVY_MINIMUM_SCORE


def _seal(ctx: Context, stage: str, attacker: Creature, defender: Creature) -> None:
    """Apply what the dispatch queued, raise `FeatureContractError` on a veto,
    and close `ctx` (`docs/decisions.md` § w1f).

    `attacker` and `defender` are the participants a queued effect is matched
    against. The queue and the veto are read off private slots, for the hot
    path (`docs/decisions.md` § w1j).
    """
    if ctx._pending:
        apply_pending(ctx, attacker, defender)
    if ctx._frame.veto_reason is not None:
        raise FeatureContractError(
            f"{ctx.veto_reason} vetoed at {stage}, which the attack pipeline "
            "cannot honour: the attack has been made and only its declaration "
            "can be called off. A feature that means to stop an attack gates it "
            "at on_declare_attack or on_incoming_attack_declared."
        )
    ctx.close()


def resolve_attack(
    attacker: Creature,
    defender: Creature,
    *,
    rng: Rng,
    weapon: Weapon | None = None,
    ability: Ability | None = None,
    contexts: AttackContexts = FRESH,
    trigger: Trigger | None = None,
    log: EventLog | None = None,
    world: World | None = None,
    attack_action: bool = False,
    opportunity: bool = False,
    light: bool = False,
    spell: Spell | None = None,
) -> AttackResult:
    """Resolve one attack by `attacker` against `defender`.

    `weapon` defaults to what the attacker has equipped and `ability` to what
    `attack_ability()` derives from it. `contexts` decides where the contexts
    come from; `trigger` is the APL's `trigger.*` root, told what is being
    offered immediately before each dispatch that can carry gated handlers.
    `log`, when given, is written the `ATTACK`, `ATTACK_ROLL` and `DAMAGE_ROLL`
    records above. `world` holds the enemies a ranged attack's close-combat
    Disadvantage is asked about; a melee attack never reads it.
    `attack_action`, `opportunity`, `light` and `spell` are
    `AttackDeclaredContext`'s; the damage of a `light` attack takes the
    ability modifier only when it is negative.

    Raises `ValueError` when there is no weapon or the target is out of its
    reach or range, and `EngineAssemblyError` for a ranged attack with no
    `world`. Legality and cost are not asked.
    """
    if weapon is None:
        weapon = attacker.weapon
        if weapon is None:
            raise ValueError(f"{attacker.name} has no weapon to attack with")
    ranged = True
    if weapon.ranged:
        disadvantage = _ranged_disadvantage(attacker, defender, weapon, world)
    elif within_reach(attacker, defender, weapon):
        disadvantage = None
        ranged = False
    elif weapon.has(WeaponProperty.THROWN):
        disadvantage = _ranged_disadvantage(attacker, defender, weapon, world)
    else:
        raise ValueError(
            f"{attacker.name} at {attacker.position} cannot reach {defender.name} "
            f"at {defender.position} with {weapon.reach_ft} ft of {weapon.name}"
        )
    if ability is None:
        ability = attack_ability(attacker, weapon)
    # Hoisted past `Creature.dispatch()`: nine dispatches per resolution
    # (`docs/decisions.md` § w0i).
    strike = attacker.dispatcher.dispatch
    parry = defender.dispatcher.dispatch

    if trigger is not None:
        trigger.bind()
    declared = contexts.declared(
        attacker=attacker,
        defender=defender,
        weapon=weapon,
        ability=ability,
        ranged=ranged,
        attack_action=attack_action,
        opportunity=opportunity,
        light=light,
        spell=spell,
    )
    if disadvantage is not None:
        declared.stamp("engine.attack", None)
        declared.impose_disadvantage(disadvantage)
    if _too_heavy(attacker, weapon):
        declared.stamp("engine.attack", None)
        declared.impose_disadvantage(f"{weapon.name} is Heavy")
    strike(ON_DECLARE_ATTACK, declared)
    parry(ON_INCOMING_ATTACK_DECLARED, declared)
    if declared._pending:
        apply_pending(declared, attacker, defender)
    if declared.vetoed:
        declared.close()
        contexts.release()
        if log is not None:
            log.write((ATTACK, attacker.name, defender.name, weapon.name, None, 0))
        return PREVENTED
    had_advantage = declared.had_advantage
    had_disadvantage = declared.had_disadvantage
    attack_bonus = modifier_total(declared.bonus, rng)
    # Rolled here rather than at the comparison below, which a natural 1 or 20
    # never reaches: a die drawn on some paths and not others would make the
    # stream depend on the outcome it is deciding.
    ac_bonus = modifier_total(declared.ac_bonus, rng)
    declared.close()

    if had_advantage:
        natural = max(rng.roll(20), rng.roll(20))
    elif had_disadvantage:
        natural = min(rng.roll(20), rng.roll(20))
    else:
        natural = rng.roll(20)
    trained = attacker.stats.trained_weapons
    if trained is None or weapon.name in trained:
        attack_bonus += attacker.proficiency_bonus
    total = natural + attacker.modifier(ability) + attack_bonus

    rolled = contexts.rolled(
        attacker=attacker,
        defender=defender,
        weapon=weapon,
        natural=natural,
        total=total,
        attack=declared,
    )
    if log is not None and log.full:
        log.write(
            (
                ATTACK_ROLL,
                attacker.name,
                defender.name,
                natural,
                total,
                had_advantage,
                had_disadvantage,
            )
        )
    strike(ON_ATTACK_ROLLED, rolled)
    critical_if_hit = rolled.is_critical
    _seal(rolled, "on_attack_rolled", attacker, defender)

    if natural == NATURAL_ONE:
        outcome = Outcome.CRITICAL_MISS
    elif natural == NATURAL_TWENTY or total >= defender.armour_class + ac_bonus:
        # This decides whether a hit is a critical one. It never decides
        # whether the roll hit (`docs/decisions.md` § w1f).
        outcome = Outcome.CRITICAL_HIT if critical_if_hit else Outcome.HIT
    else:
        outcome = Outcome.MISS

    damage_dealt = 0
    if outcome.is_hit:
        critical = outcome.is_critical
        bag = contexts.bag()
        if trigger is not None:
            trigger.bind(crit=critical)
        hit = contexts.hit(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage=bag,
            attack=declared,
        )
        hit.stamp("engine.attack", None)
        # The ability modifier goes in `flat`, which a crit never doubles
        # (DESIGN.md § Structural prevention).
        damage = weapon.damage
        modifier = attacker.modifier(ability)
        if light and modifier > 0:
            modifier = 0
        if isinstance(damage, Dice):
            bag.add(dice=damage, flat=modifier, damage_type=weapon.damage_type)
        else:
            # Two parts: one flat of weapon and modifier could sum to 0, an
            # empty contribution `add()` refuses (`docs/decisions.md` § w2f2).
            bag.add(flat=damage, damage_type=weapon.damage_type)
            if modifier:
                bag.add(flat=modifier, damage_type=weapon.damage_type)
        strike(ON_HIT, hit)
        parry(ON_HIT_TAKEN, hit)
        _seal(hit, "on_hit or on_hit_taken", attacker, defender)

        damage_roll = contexts.damage_roll(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            is_critical=critical,
            damage=bag,
            attack=declared,
        )
        strike(ON_DAMAGE_ROLL, damage_roll)
        _seal(damage_roll, "on_damage_roll", attacker, defender)

        amounts = roll_damage(
            bag.parts, rng=rng, base_type=weapon.damage_type, critical=critical
        )
        if log is not None and log.full:
            log.write(
                (
                    DAMAGE_ROLL,
                    attacker.name,
                    defender.name,
                    critical,
                    tuple(amounts.items()),
                )
            )
        if trigger is not None:
            # `bind()` replaces the offer, so `crit` is re-bound with the
            # estimate (`docs/decisions.md` § w1f).
            trigger.bind(crit=critical, damage_estimate=sum(amounts.values()))
        damage_dealt = resolve_damage(
            defender,
            amounts,
            rng=rng,
            attacker=attacker,
            contexts=contexts,
            critical=critical,
            attack=declared,
            is_hit=True,
        )
    else:
        miss = contexts.missed(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage=contexts.bag(),
            attack=declared,
        )
        strike(ON_MISS, miss)
        _seal(miss, "on_miss", attacker, defender)
        # Damage added on a miss is resolved like a hit's, without
        # `on_damage_roll` (`docs/decisions.md` § w1f).
        parts = miss.damage.parts
        if parts:
            amounts = roll_damage(
                parts, rng=rng, base_type=weapon.damage_type, critical=False
            )
            if log is not None and log.full:
                log.write(
                    (
                        DAMAGE_ROLL,
                        attacker.name,
                        defender.name,
                        False,
                        tuple(amounts.items()),
                    )
                )
            if trigger is not None:
                trigger.bind(damage_estimate=sum(amounts.values()))
            damage_dealt = resolve_damage(
                defender,
                amounts,
                rng=rng,
                attacker=attacker,
                contexts=contexts,
                attack=declared,
            )

    resolved = contexts.resolved(
        attacker=attacker,
        defender=defender,
        weapon=weapon,
        outcome=outcome,
        damage_dealt=damage_dealt,
        attack=declared,
    )
    strike(ON_ATTACK_RESOLVED, resolved)
    _seal(resolved, "on_attack_resolved", attacker, defender)
    contexts.release()
    if log is not None:
        log.write(
            (ATTACK, attacker.name, defender.name, weapon.name, outcome, damage_dealt)
        )

    return AttackResult(outcome, damage_dealt)
