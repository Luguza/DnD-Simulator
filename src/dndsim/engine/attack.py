"""The attack resolution order.

**declare -> roll -> hit/crit/miss, each side answering once -> damage ->
resolved**, the damage resolved through `engine/damage.py`.

Sources:

- a natural 20 hits and is a Critical Hit, a natural 1 misses — XPHB, "D20
  Tests" -> Attack Rolls, "Rolling 20 or 1" (`rules/constants.py`)
- a Critical Hit below 20 still has to hit — `docs/decisions.md` § w1f
- a miss turned into a hit, and a hit into a miss, before the hit's riders and
  its damage — `docs/decisions.md` § w3r; the observers after the two sides,
  § w3w
- Finesse — XPHB, "Equipment" -> Weapon Properties, Finesse; taking the better
  modifier is `docs/decisions.md` § w1f
- damage on a miss is rolled without `on_damage_roll` or `on_damage_rolled` —
  `docs/decisions.md` § w1f, § w3s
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
from types import MappingProxyType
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
    land_damage,
    roll_damage,
)
from dndsim.engine.observers import observe, observed
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.hooks.contexts import (
    WEAPON_SOURCE,
    AttackDeclaredContext,
    AttackResolvedContext,
    AttackRollContext,
    Context,
    DamageBag,
    DamageRollContext,
    DamageRolledContext,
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
    ON_DAMAGE_ROLLED,
    ON_DECLARE_ATTACK,
    ON_HIT,
    ON_HIT_TAKEN,
    ON_INCOMING_ATTACK_DECLARED,
    ON_MISS,
    ON_OBSERVED_ATTACK_DECLARED,
    ON_OBSERVED_ATTACK_RESOLVED,
    ON_OBSERVED_ATTACK_ROLLED,
    ON_OBSERVED_HIT,
    ON_OBSERVED_MISS,
)
from dndsim.hooks.registry import HookSpec
from dndsim.rules.constants import (
    CELL_SIZE_FT,
    CLOSE_COMBAT,
    HEAVY_MINIMUM_SCORE,
    LONG_RANGE,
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
    (`docs/decisions.md` § w1f). `damage_dealt` is what `land_damage()`
    returned: 0 on a miss that dealt no damage, and 0 on a hit that landed on an
    immunity.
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
at `LogLevel.FULL` only: as it was thrown, and once more if a handler changed
its numbers before the attack was settled."""

DAMAGE_ROLL: Final = "damage_roll"
"""`(DAMAGE_ROLL, attacker, defender, critical, ((type, amount), ...))`, at
`LogLevel.FULL` only: what the dice came to once every handler
had seen them, before any defence."""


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
        attack: AttackDeclaredContext,
    ) -> AttackRollContext: ...

    def hit(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> HitContext: ...

    def missed(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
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

    def miss_bag(self) -> DamageBag: ...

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
        attack: AttackDeclaredContext,
    ) -> AttackRollContext:
        return AttackRollContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            roll=attack.roll,
            crit_threshold=attacker.crit_threshold,
            attack=attack,
        )

    def hit(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> HitContext:
        return HitContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            roll=attack.roll,
            damage=damage,
            attack=attack,
        )

    def missed(
        self,
        *,
        attacker: Creature,
        defender: Creature,
        weapon: Weapon,
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> MissContext:
        return MissContext(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            roll=attack.roll,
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

    def miss_bag(self) -> DamageBag:
        return self.bag()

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
        "_miss_bag",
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
        self._miss_bag = DamageBag()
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
            attack=self._declared,
        )
        self._hit = fresh.hit(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            damage=self._bag,
            attack=self._declared,
        )
        self._missed = fresh.missed(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            damage=self._miss_bag,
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
        attack: AttackDeclaredContext,
    ) -> AttackRollContext:
        ctx = self._rolled
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            roll=attack.roll,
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
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> HitContext:
        ctx = self._hit
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            roll=attack.roll,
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
        damage: DamageBag,
        attack: AttackDeclaredContext,
    ) -> MissContext:
        ctx = self._missed
        ctx.reopen(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            roll=attack.roll,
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
        """The hit's bag, emptied; the damage roll shares it."""
        bag = self._bag
        bag.clear()
        return bag

    def miss_bag(self) -> DamageBag:
        """The miss's bag, emptied. Its own, because a miss turned into a hit
        and back deals what was added to it."""
        bag = self._miss_bag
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


_NOBODY: Final[Mapping[HookSpec, int]] = MappingProxyType({})

FRESH: Final[AttackContexts] = FreshContexts()
"""The default: allocate. Stateless, so one instance serves every caller."""


def attack_ability(attacker: Creature, weapon: Weapon) -> Ability:
    """Which ability score this attack is made with.

    Strength for a Melee weapon and Dexterity for a Ranged one, or the better
    of the two for a Finesse weapon and for a Melee one the attacker is
    `dexterous_with`. A Thrown melee weapon keeps its melee
    ability when thrown (`docs/decisions.md` § w1f, § w2f2, § w4l).
    """
    dexterous = attacker.dexterous_with
    if WeaponProperty.FINESSE in weapon.properties or (
        dexterous is not None and not weapon.ranged and dexterous(weapon)
    ):
        dexterity = attacker.modifier(Ability.DEXTERITY)
        strength = attacker.modifier(Ability.STRENGTH)
        return Ability.DEXTERITY if dexterity > strength else Ability.STRENGTH
    return Ability.DEXTERITY if weapon.ranged else Ability.STRENGTH


def within_reach(attacker: Creature, defender: Creature, weapon: Weapon) -> bool:
    """Whether `defender` can be hit by `attacker` swinging `weapon`.

    The reach is the weapon being swung's, which is not always the one the
    attacker has equipped, as the attacker's effects lengthen it, measured
    between the two footprints through `in_reach()` (`docs/decisions.md` § w0g3, § w1d).
    """
    return in_reach(
        attacker.position,
        defender.position,
        attacker.reach_with(weapon),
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
) -> tuple[str, ...]:
    """Every reason a ranged attack has Disadvantage: one a feature ignores
    leaves the other standing.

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
    reasons = (LONG_RANGE,) if distance > range_ft[0] else ()
    for enemy in enemies_of(world, attacker):
        # The flag, not the condition: `engine/` names none (§ w2c).
        if (
            not any(effect.INCAPACITATES for effect in enemy.effects.active)
            and in_reach(
                attacker.position,
                enemy.position,
                CELL_SIZE_FT,
                origin_size=attacker.size,
                destination_size=enemy.size,
            )
            and enemy.can_see(attacker)
        ):
            return (CLOSE_COMBAT, *reasons)
    return reasons


def _too_heavy(attacker: Creature, weapon: Weapon) -> bool:
    """Whether `attacker`'s score is below what `weapon`, a Heavy one, asks:
    Strength for a Melee weapon, Dexterity for a Ranged one."""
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


def _write_roll(
    log: EventLog, declared: AttackDeclaredContext, since: int, until: int
) -> None:
    """Write the roll as it now stands, credited to who applied between the two
    marks and to who has changed it since."""
    roll = declared.roll
    log.credit(
        (
            ATTACK_ROLL,
            declared.attacker.name,
            declared.defender.name,
            roll._natural,
            roll._total,
            roll._edge > 0,
            roll._edge < 0,
        ),
        since,
        until,
        named=roll.changed_by if roll._changes else (),
    )


def _miss(
    declared: AttackDeclaredContext,
    attacker: Creature,
    defender: Creature,
    weapon: Weapon,
    contexts: AttackContexts,
) -> DamageBag:
    """Offer the attacker its miss, and return the damage to deal if the
    attack stays one. Whether it did is on the roll."""
    bag = contexts.miss_bag()
    if ON_MISS not in attacker.dispatcher.listened and not observed(
        attacker, ON_OBSERVED_MISS
    ):
        return bag
    bag._type = weapon.damage_type
    miss = contexts.missed(
        attacker=attacker,
        defender=defender,
        weapon=weapon,
        damage=bag,
        attack=declared,
    )
    attacker.dispatcher.dispatch(ON_MISS, miss)
    # Asked again: the miss's own handlers may have set somebody watching.
    if observed(attacker, ON_OBSERVED_MISS):
        roll = declared.roll
        observe(ON_OBSERVED_MISS, miss, attacker, still=lambda: not roll.outcome.is_hit)
    _seal(miss, "on_miss", attacker, defender)
    return bag


def _land(
    declared: AttackDeclaredContext,
    attacker: Creature,
    defender: Creature,
    weapon: Weapon,
    modifier: int,
    bag: DamageBag,
    contexts: AttackContexts,
) -> HitContext:
    """The hit's context, with the weapon's own damage in `bag`."""
    hit = contexts.hit(
        attacker=attacker,
        defender=defender,
        weapon=weapon,
        damage=bag,
        attack=declared,
    )
    hit.stamp(WEAPON_SOURCE, None)
    bag._type = weapon.damage_type
    # The ability modifier goes in `flat`, which a crit never doubles
    # (DESIGN.md § Structural prevention).
    damage = weapon.damage
    if isinstance(damage, Dice):
        bag.add(dice=damage, flat=modifier)
    else:
        # Two parts: one flat of weapon and modifier could sum to 0, an
        # empty contribution `add()` refuses (`docs/decisions.md` § w2f2).
        bag.add(flat=damage)
        if modifier:
            bag.add(flat=modifier)
    return hit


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

    The attack is one event: what handlers ask for in it is resolved once it is
    over, before this returns, unless a wider event is open.
    """
    if weapon is None:
        weapon = attacker.weapon
        if weapon is None:
            raise ValueError(f"{attacker.name} has no weapon to attack with")
    ranged = True
    disadvantages: tuple[str, ...] = ()
    if weapon.ranged:
        disadvantages = _ranged_disadvantage(attacker, defender, weapon, world)
    elif within_reach(attacker, defender, weapon):
        ranged = False
    elif weapon.has(WeaponProperty.THROWN):
        disadvantages = _ranged_disadvantage(attacker, defender, weapon, world)
    else:
        raise ValueError(
            f"{attacker.name} at {attacker.position} cannot reach {defender.name} "
            f"at {defender.position} with {attacker.reach_with(weapon)} ft of "
            f"{weapon.name}"
        )
    if ability is None:
        ability = attack_ability(attacker, weapon)
    # Hoisted past `Creature.dispatch()`, for the hot path (`docs/decisions.md`
    # § w0i).
    strike = attacker.dispatcher.dispatch
    parry = defender.dispatcher.dispatch
    # What each side listens to. A hook nobody does is not dispatched, and a
    # context only it would be handed is not built (`docs/decisions.md` § w3x).
    striking = attacker.dispatcher.listened
    parrying = defender.dispatcher.listened

    # Not a `with` block, for the hot path; like `release()`, not reached when
    # an exception escapes.
    follow_ups = attacker.effects.follow_ups
    # Who here observes what: one live mapping, empty in most fights.
    watched: Mapping[HookSpec, int] = _NOBODY
    if follow_ups is not None:
        follow_ups.begin()
        watched = follow_ups.observed
    # A `SUMMARY` log, the runner's, credits nobody and is spared the asking.
    full = log is not None and log.full
    began = log.mark() if log is not None and full else 0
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
    for reason in disadvantages:
        declared.stamp(WEAPON_SOURCE, None)
        declared.impose_disadvantage(reason)
    if WeaponProperty.HEAVY in weapon.properties and _too_heavy(attacker, weapon):
        declared.stamp(WEAPON_SOURCE, None)
        declared.impose_disadvantage(f"{weapon.name} is Heavy")
    if ON_DECLARE_ATTACK in striking:
        strike(ON_DECLARE_ATTACK, declared)
    if ON_INCOMING_ATTACK_DECLARED in parrying:
        parry(ON_INCOMING_ATTACK_DECLARED, declared)
    if watched:
        observe(ON_OBSERVED_ATTACK_DECLARED, declared, attacker, defender)
    if declared._pending:
        apply_pending(declared, attacker, defender)
    if declared._frame.veto_reason is not None:
        declared.close()
        contexts.release()
        if log is not None:
            log.credit(
                (ATTACK, attacker.name, defender.name, weapon.name, None, 0), began
            )
        if follow_ups is not None:
            follow_ups.end()
        return PREVENTED
    bonus, ac_bonus = declared.bonus, declared.ac_bonus
    attack_bonus = modifier_total(bonus, rng) if bonus._parts else 0
    # Rolled here rather than at the comparison below, which a natural 1 or 20
    # never reaches: a die drawn on some paths and not others would make the
    # stream depend on the outcome it is deciding.
    armour_bonus = modifier_total(ac_bonus, rng) if ac_bonus._parts else 0
    declared.close()

    trained = attacker.stats.trained_weapons
    if trained is None or weapon.name in trained:
        attack_bonus += attacker.proficiency_bonus
    modifier = attacker.modifier(ability)
    roll = declared.roll
    roll.throw(rng, declared._advantage, modifier + attack_bonus)

    natural, total = roll._natural, roll._total
    rolled_at = 0
    if log is not None and full:
        rolled_at = log.mark()
        _write_roll(log, declared, began, rolled_at)
    if ON_ATTACK_ROLLED in striking or ON_OBSERVED_ATTACK_ROLLED in watched:
        rolled = contexts.rolled(
            attacker=attacker, defender=defender, weapon=weapon, attack=declared
        )
        strike(ON_ATTACK_ROLLED, rolled)
        if watched:
            observe(ON_OBSERVED_ATTACK_ROLLED, rolled, attacker)
        _seal(rolled, "on_attack_rolled", attacker, defender)
    roll.compare(
        defender.armour_class + armour_bonus,
        crit_threshold=attacker.crit_threshold,
        critical=bool(declared._critical._reasons),
    )

    # Each side answers once, and before the riders of a hit are spent on it:
    # the attacker a miss, then the defender a hit (`docs/decisions.md` § w3r).
    missed: DamageBag | None = None
    hit: HitContext | None = None
    bag: DamageBag | None = None
    offered_crit = False
    if light and modifier > 0:
        modifier = 0
    # Off the slot, for the hot path; every change to the roll keeps it true.
    outcome = roll._outcome
    # What of the log is the hit's damage, and what the miss's: each is credited
    # to the handlers of its own.
    riding = missing = missing_until = 0
    if not outcome.is_hit:
        if log is not None and full:
            missing = log.mark()
        missed = _miss(declared, attacker, defender, weapon, contexts)
        if log is not None and full:
            missing_until = log.mark()
        outcome = roll._outcome
    if outcome.is_hit:
        offered_crit = outcome.is_critical
        if trigger is not None:
            trigger.bind(crit=offered_crit)
        bag = contexts.bag()
        riding = log.mark() if log is not None and full else 0
        hit = _land(declared, attacker, defender, weapon, modifier, bag, contexts)
        if ON_HIT_TAKEN in parrying:
            parry(ON_HIT_TAKEN, hit)
        if watched:
            observe(
                ON_OBSERVED_HIT,
                hit,
                attacker,
                defender,
                still=lambda: roll.outcome.is_hit,
            )
        landed, outcome = outcome, roll._outcome
        if outcome is not landed and not outcome.is_hit:
            _seal(hit, "on_hit_taken", attacker, defender)
            hit = None
            if missed is None:
                offered_crit = False
                if trigger is not None:
                    trigger.bind()
                if log is not None and full:
                    missing = log.mark()
                missed = _miss(declared, attacker, defender, weapon, contexts)
                if log is not None and full:
                    missing_until = log.mark()
                outcome = roll._outcome
                if outcome.is_hit:
                    bag = contexts.bag()
                    riding = log.mark() if log is not None and full else 0
                    hit = _land(
                        declared, attacker, defender, weapon, modifier, bag, contexts
                    )
    roll.settle()
    if log is not None and full and (roll._natural != natural or roll._total != total):
        _write_roll(log, declared, began, rolled_at)

    damage_dealt = 0
    if hit is not None and bag is not None:
        critical = outcome.is_critical
        if trigger is not None and critical is not offered_crit:
            trigger.bind(crit=critical)
        if ON_HIT in striking:
            strike(ON_HIT, hit)
        _seal(hit, "on_hit or on_hit_taken", attacker, defender)

        if ON_DAMAGE_ROLL in striking:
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

        if ON_DAMAGE_ROLLED in striking and attacker.dispatcher.handlers(
            ON_DAMAGE_ROLLED
        ):
            thrown = bag.throw(rng, critical=critical)
            if trigger is not None:
                trigger.bind(
                    crit=critical, damage_estimate=sum(thrown.amounts().values())
                )
            # Not pooled: only an attacker that listens is handed one.
            damage_rolled = DamageRolledContext(
                attacker=attacker,
                defender=defender,
                weapon=weapon,
                is_critical=critical,
                thrown=thrown,
                attack=declared,
            )
            strike(ON_DAMAGE_ROLLED, damage_rolled)
            _seal(damage_rolled, "on_damage_rolled", attacker, defender)
            amounts = thrown.amounts()
        else:
            amounts = roll_damage(bag, rng=rng, critical=critical)
        if log is not None and full:
            log.credit(
                (
                    DAMAGE_ROLL,
                    attacker.name,
                    defender.name,
                    critical,
                    tuple(amounts.items()),
                ),
                riding,
            )
        if trigger is not None:
            # `bind()` replaces the offer, so `crit` is re-bound with the
            # estimate (`docs/decisions.md` § w1f).
            trigger.bind(crit=critical, damage_estimate=sum(amounts.values()))
        damage_dealt = land_damage(
            defender,
            amounts,
            rng=rng,
            attacker=attacker,
            contexts=contexts,
            critical=critical,
            attack=declared,
            is_hit=True,
            bypass=bag._bypass,
        )
    elif missed:
        # Damage added on a miss is resolved like a hit's, without the damage
        # roll's two hooks (`docs/decisions.md` § w1f, § w3s).
        amounts = roll_damage(missed, rng=rng, critical=False)
        if log is not None and full:
            log.credit(
                (
                    DAMAGE_ROLL,
                    attacker.name,
                    defender.name,
                    False,
                    tuple(amounts.items()),
                ),
                missing,
                missing_until,
            )
        if trigger is not None:
            trigger.bind(damage_estimate=sum(amounts.values()))
        damage_dealt = land_damage(
            defender,
            amounts,
            rng=rng,
            attacker=attacker,
            contexts=contexts,
            attack=declared,
            bypass=missed._bypass,
        )

    if ON_ATTACK_RESOLVED in striking or ON_OBSERVED_ATTACK_RESOLVED in watched:
        resolved = contexts.resolved(
            attacker=attacker,
            defender=defender,
            weapon=weapon,
            outcome=outcome,
            damage_dealt=damage_dealt,
            attack=declared,
        )
        strike(ON_ATTACK_RESOLVED, resolved)
        if watched:
            observe(ON_OBSERVED_ATTACK_RESOLVED, resolved, attacker)
        _seal(resolved, "on_attack_resolved", attacker, defender)
    contexts.release()
    if log is not None:
        record = (
            ATTACK,
            attacker.name,
            defender.name,
            weapon.name,
            outcome,
            damage_dealt,
        )
        if full:
            log.credit(record, began)
        else:
            log.write(record)
    if follow_ups is not None:
        follow_ups.end()

    return AttackResult(outcome, damage_dealt)
