"""One creature's turn, and the initiative roll that places it in the order.

A turn is its two boundaries and the offers between them. Each boundary sweeps
the encounter's clock before its hooks and after them; the start hands back
the creature's once-per budgets and its economy, rolls a dying creature's death
save, and both roll the repeat saves of the effects whose `RepeatSave` names
them. Between the two the loop offers every Command the creature can still pay
for, asks the policy, carries out what it chose and asks again, until it
declines or nothing is left (`docs/decisions.md` § w2c; DESIGN.md § The APL).
Movement is offered the same way, as a `Move` toward each enemy out of reach
(`docs/decisions.md` § w2c2), and a policy may instead walk its own `Walk`,
whose destination is the policy's (`docs/decisions.md` § w2e).
"""

from collections.abc import Iterable, Sequence
from typing import Any, Final, Protocol

from dndsim.actions.attack import Attack, LightAttack
from dndsim.actions.base import Action, legal
from dndsim.actions.dash import Dash
from dndsim.actions.disengage import Disengage
from dndsim.actions.dodge import Dodge
from dndsim.actions.move import Move, Walk
from dndsim.actions.pick_up import PickUpWeapon
from dndsim.actions.routine import Routine
from dndsim.actions.stabilize import Stabilize
from dndsim.actions.stand_up import StandUp
from dndsim.actions.unarmed import endings, loosen_grapples, unarmed_options
from dndsim.core.errors import EngineAssemblyError
from dndsim.core.rng import Rng
from dndsim.core.timeline import InitiativeKey, TimeKey, TurnPhase
from dndsim.creatures.creature import Creature
from dndsim.creatures.dummy import TargetDummy
from dndsim.creatures.effects import one_event
from dndsim.creatures.stats import Weapon
from dndsim.engine.d20 import check_resolved, settle, throw
from dndsim.engine.dying import death_save, dying
from dndsim.engine.observers import action_taken, observe
from dndsim.engine.query import allies_of, enemies_of
from dndsim.engine.saves import saving_throw
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.hooks.contexts import (
    Against,
    CheckResolvedContext,
    InitiativeContext,
    TurnContext,
)
from dndsim.hooks.definitions import (
    ON_INITIATIVE_ROLL,
    ON_OBSERVED_TEST,
    ON_OBSERVED_TURN_END,
    ON_OBSERVED_TURN_START,
    ON_TURN_END,
    ON_TURN_START,
)
from dndsim.hooks.registry import HookSpec
from dndsim.rules.enums import (
    Ability,
    ActionCost,
    ActionKind,
    SaveOutcome,
    SaveRepeat,
    WeaponProperty,
)

__all__ = [
    "DEATH_SAVE",
    "INITIATIVE",
    "MAX_COMMANDS_PER_TURN",
    "SURPRISED",
    "TURN_END",
    "TURN_START",
    "Policy",
    "offers",
    "roll_initiative",
    "take_turn",
]

INITIATIVE: Final = "initiative"
"""`(INITIATIVE, creature, natural, total, tiebreak)`, at every level."""

TURN_START: Final = "turn_start"
"""`(TURN_START, round, creature)`, at every level, after the start's sweep."""

TURN_END: Final = "turn_end"
"""`(TURN_END, round, creature)`, at every level, before the end's sweep."""

DEATH_SAVE: Final = "death_save"
"""`(DEATH_SAVE, creature, natural, successes, failures)`, at every level."""

SURPRISED: Final = "Surprised"
"""The reason a surprised creature's Initiative roll has Disadvantage."""

MAX_COMMANDS_PER_TURN: Final = 32
"""How many Commands one turn may carry out before `take_turn()` raises."""

_TIEBREAK_FACES: Final = 2**32


class Policy(Protocol):
    """What decides a turn: given the Commands on offer, the one to take, or
    `None` to end the turn. Must return one of `offers` itself, or a `Walk`
    of the acting creature's own."""

    def choose(
        self, actor: Creature, offers: Sequence[Action[Any]]
    ) -> Action[Any] | None: ...


def roll_initiative(
    creature: Creature, *, rng: Rng, surprised: bool = False
) -> InitiativeKey:
    """Roll `creature`'s initiative and return its place in the order.

    A Dexterity check between `on_initiative_roll` and `on_check_resolved`,
    then one independent uniform draw for the tiebreak,
    `(rng.roll(2**32) - 1) / 2**32` (DESIGN.md § Initiative is a key, not an
    index). A `surprised` creature rolls with Disadvantage (XPHB "Surprise").
    Sets nothing on `creature`.
    """
    log = creature.effects.log
    began = 0 if log is None else log.mark()
    rolling = InitiativeContext(creature=creature)
    if surprised:
        rolling.stamp("engine.initiative", None)
        rolling.impose_disadvantage(SURPRISED)
        rolling.stamp(None, None)
    creature.dispatch(ON_INITIATIVE_ROLL, rolling)
    observe(ON_OBSERVED_TEST, rolling, creature)
    settle(
        rolling,
        "vetoed at on_initiative_roll, which cannot be called off: every "
        "combatant has a place in the order. A feature that means to change "
        "the roll grants advantage or adds to the total through ctx.bonus.",
        creature,
    )
    roll = throw(rolling, creature.modifier(Ability.DEXTERITY), rng)
    check_resolved(
        creature,
        CheckResolvedContext(
            creature=creature, ability=Ability.DEXTERITY, dc=None, roll=roll
        ),
    )
    natural, total = roll.natural, roll.total
    tiebreak = (rng.roll(_TIEBREAK_FACES) - 1) / _TIEBREAK_FACES
    key = InitiativeKey(
        initiative=total,
        dexterity=creature.stats.abilities[Ability.DEXTERITY],
        player_character=creature.player_character,
        tiebreak=tiebreak,
    )
    if log is not None:
        log.credit((INITIATIVE, creature.name, natural, total, tiebreak), began)
    return key


def offers(world: World, actor: Creature) -> list[Action[Any]]:
    """Every Command `actor` could take now and pay for, in a fixed order.

    Built from the Commands in `actions/` against the roster — an attack
    and a Light attack against each enemy with each weapon held, carried or
    made for the attack,
    the Unarmed Strike's options against each enemy, an escape from each
    grapple `actor` is held in and a release of each it holds, a pick-up of
    each weapon dropped, and a target dummy's scripted `Routine` — and from
    the `commands()` of each `Feature` attached to `actor`, in attachment
    order; then filtered by `is_legal()`. Spends nothing.
    """
    log = world.log
    enemies = enemies_of(world, actor)
    arms = _arms(actor)
    candidates: list[Action[Any]] = [
        Attack(actor, enemy, weapon=weapon, log=log, world=world)
        for enemy in enemies
        for weapon in arms
    ]
    if actor.economy.light_attack is not None:
        candidates.extend(
            LightAttack(actor, enemy, weapon=weapon, log=log, world=world)
            for enemy in enemies
            for weapon in arms
            if weapon.has(WeaponProperty.LIGHT)
        )
    attacks = len(candidates)
    if isinstance(actor, TargetDummy) and actor.spec.damage_per_round:
        candidates.append(Routine(actor, world=world, log=log))
    for source in actor.dispatcher.sources():
        if isinstance(source, Feature):
            candidates.extend(source.commands(world))
    candidates.extend(Stabilize(actor, ally) for ally in allies_of(world, actor))
    candidates.extend((Dodge(actor), Disengage(actor), Dash(actor)))
    candidates.extend(
        PickUpWeapon(actor, weapon) for weapon in _distinct(w for w, _ in actor.dropped)
    )
    candidates.extend(endings(world, actor))
    candidates.append(StandUp(actor))
    candidates.extend(Move(actor, enemy, world=world) for enemy in enemies)
    offered = legal(actor, candidates[:attacks])
    # Already asked: `unarmed_options()` returns only the legal ones.
    offered.extend(unarmed_options(world, actor, enemies))
    offered.extend(legal(actor, candidates[attacks:]))
    return offered


def _distinct(weapons: Iterable[Weapon]) -> list[Weapon]:
    found: list[Weapon] = []
    for weapon in weapons:
        if weapon not in found:
            found.append(weapon)
    return found


def _arms(actor: Creature) -> list[Weapon]:
    """Each weapon `actor` holds, carries or can make, once, in that order."""
    return _distinct((*actor.held, *actor.stowed, *actor.makes))


def take_turn(
    world: World, creature: Creature, round_number: int, *, policy: Policy, rng: Rng
) -> int:
    """Run `creature`'s turn in round `round_number`, and return how many
    Commands it carried out.

    Raises `EngineAssemblyError` when the policy chooses something it was not
    offered and that is not the creature's own `Walk`, or keeps choosing past
    `MAX_COMMANDS_PER_TURN`. A `Walk` it chose that cannot be taken raises
    `ValueError` from `execute()`.
    """
    key = creature.initiative
    start = TimeKey(round_number, key, TurnPhase.START)
    end = TimeKey(round_number, key, TurnPhase.END)
    clock = world.clock
    log = world.log

    world.turn_begun(creature)
    # One event: a follow-up finds the creature its turn has begun for.
    with world.aftermath:
        clock.expire_before(start)
        if log is not None:
            log.write((TURN_START, round_number, creature.name))
        for other in world:
            other.dispatcher.resets.turn_started(own=other is creature)
        # Before the economy, which reads Speed: a grapple whose grappler died
        # since leaves the turn its movement.
        loosen_grapples(world, creature)
    # Both saves before the economy, which reads Speed: a Speed-0 condition
    # saved off, or a death save that wakes the creature, leaves the turn its
    # full movement.
    _repeat_saves(world, creature, SaveRepeat.TURN_START, rng)
    if dying(creature):
        with world.aftermath:
            result = death_save(creature, rng=rng)
            if log is not None:
                log.credit(
                    (
                        DEATH_SAVE,
                        creature.name,
                        result.natural,
                        result.successes,
                        result.failures,
                    ),
                    named=result.changed_by,
                )
    if creature.dead:
        # A dead creature takes no turn, but the clock still passes it.
        with world.aftermath:
            clock.expire_after(start)
        with world.aftermath:
            clock.expire_before(end)
        if log is not None:
            log.write((TURN_END, round_number, creature.name))
        with world.aftermath:
            clock.expire_after(end)
        return 0
    creature.economy.turn_started(creature.pace_ft)
    _announce(ON_TURN_START, ON_OBSERVED_TURN_START, creature, start)
    with world.aftermath:
        clock.expire_after(start)

    taken = 0
    while True:
        offered = offers(world, creature)
        # Nothing on offer still leaves the policy its own `Walk` while
        # movement is left (`docs/decisions.md` § w2e).
        if creature.dead or (not offered and creature.economy.movement_ft <= 0):
            break
        choice = policy.choose(creature, offered)
        if choice is None:
            break
        if not any(choice is offer for offer in offered) and not (
            isinstance(choice, Walk) and choice.actor is creature
        ):
            raise EngineAssemblyError(
                f"the policy for {creature.name} chose {choice!r}, which was not "
                "offered; a policy picks one of the Commands it is handed"
            )
        if taken == MAX_COMMANDS_PER_TURN:
            raise EngineAssemblyError(
                f"the policy for {creature.name} chose a {MAX_COMMANDS_PER_TURN + 1}"
                "th Command in one turn; only a free Command that stays legal "
                "can be chosen that often, and choosing it forever ends nothing"
            )
        choice.execute(rng=rng)
        taken += 1

    for _ in range(creature.economy.abandon_attacks()):
        # An Attack action with attacks left is over with the turn.
        action_taken(creature, Attack.ID, ActionKind.ATTACK, ActionCost.ACTION)
    creature.economy.turn_ended()
    with world.aftermath:
        clock.expire_before(end)
    _repeat_saves(world, creature, SaveRepeat.TURN_END, rng)
    if not creature.dead:
        _announce(ON_TURN_END, ON_OBSERVED_TURN_END, creature, end)
    if log is not None:
        log.write((TURN_END, round_number, creature.name))
    with world.aftermath:
        clock.expire_after(end)
    return taken


def _announce(
    spec: HookSpec, theirs: HookSpec, creature: Creature, time: TimeKey
) -> None:
    """Dispatch a turn boundary: `spec` to `creature` and `theirs` to everyone
    else."""
    turn = TurnContext(creature=creature, time=time)
    creature.dispatch(spec, turn)
    observe(theirs, turn, creature)
    settle(
        turn,
        f"vetoed at {spec.name}, which cannot be called off: a turn boundary "
        "is a position on the clock.",
        creature,
    )
    turn.close()


def _repeat_saves(world: World, creature: Creature, when: SaveRepeat, rng: Rng) -> None:
    """Roll the repeat save of every effect on `creature` that asks for one at
    `when`, ending each that is saved against."""
    effects = creature.effects
    for effect in tuple(effects):
        # What followed from the turn, or from an earlier save, can kill it.
        if creature.dead:
            return
        repeat = effect.repeat_save
        if repeat is None or repeat.when is not when:
            continue
        # An earlier save's handlers may have ended this one already.
        if not any(held is effect for held in effects):
            continue
        caster = effect.caster
        imposer = None if caster is None else world.holder(caster)
        with one_event(creature):
            result = saving_throw(
                creature,
                ability=repeat.ability,
                dc=repeat.dc,
                rng=rng,
                imposed_by=imposer,
                against=Against(effect.name, effect.CONDITIONS, repeat.spell),
                log=world.log,
            )
            if result.outcome is SaveOutcome.SUCCESS and any(
                held is effect for held in effects
            ):
                effects.remove(effect)
