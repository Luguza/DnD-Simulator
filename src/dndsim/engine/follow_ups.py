"""What each kind of follow-up does once the event it was asked in is over.

The kinds are `hooks/contexts.py`'s `FollowUp`. One whose moment has gone, a
dead target or an attack out of reach, does nothing. `docs/decisions.md` § w3t,
§ w4m.
"""

from typing import ClassVar, assert_never

from dndsim.actions.attack import Attack
from dndsim.actions.move import Approach, Heading, Walk
from dndsim.actions.opportunity_attack import OpportunityAttacks
from dndsim.actions.unarmed import loosen_grapples
from dndsim.core.errors import EngineAssemblyError, FeatureContractError
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, apply_pending
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import Trigger
from dndsim.engine.damage import resolve_damage
from dndsim.engine.dying import slay
from dndsim.engine.forced_movement import pull, push, teleport
from dndsim.engine.healing import grant_temp_hp, heal
from dndsim.engine.observers import action_refused, action_taken
from dndsim.engine.saves import force_save, saving_throw
from dndsim.engine.triggers import Allowance
from dndsim.engine.world import World
from dndsim.hooks.contexts import (
    Combatant,
    DealDamage,
    FollowUp,
    ForceSave,
    GiveEffect,
    GiveTempHp,
    Heal,
    Kill,
    LeaveReachContext,
    MakeAttack,
    MakeOpportunityAttack,
    MoveUpTo,
    Pull,
    Push,
    StraightToward,
    Teleport,
)
from dndsim.hooks.definitions import ON_LEAVE_REACH
from dndsim.rules.enums import ActionCost, SaveOutcome

__all__ = ["FollowUpAttack", "resolve_follow_up"]


class FollowUpAttack(Attack):
    """An attack a handler asked for: no action of its own, not part of the
    Attack action, and made with what is in hand, thrown, or drawn as an equip
    an attack of that action left this turn."""

    __slots__ = ()

    ID: ClassVar[str] = "follow_up_attack"
    COST: ClassVar[ActionCost | None] = None


def resolve_follow_up(world: World, source: str, request: FollowUp) -> None:
    """Carry out `request`, which `source` asked for, on `world`'s creatures.

    Raises `EngineAssemblyError` for a creature that is not seated in `world`.
    """
    match request:
        case ForceSave():
            _force_save(world, source, request)
        case MakeAttack():
            _attack(world, source, request)
        case MakeOpportunityAttack():
            _opportunity(world, request)
        case MoveUpTo():
            _move(world, source, request)
        case _:
            target = _seated(world, request.target)
            if not target.dead:
                _affect(world, source, request, target)


def _affect(
    world: World,
    source: str,
    request: DealDamage
    | Heal
    | GiveTempHp
    | GiveEffect
    | Push
    | Pull
    | Teleport
    | Kill,
    target: Creature,
) -> None:
    """Do to the living `target` what `request` asks."""
    match request:
        case DealDamage():
            rng = world.aftermath.generator()
            resolve_damage(
                target,
                {request.damage_type: request.amount.roll(rng)},
                rng=rng,
                attacker=_seated_or_none(world, request.by),
                bypass=request.bypass,
                log=world.log,
            )
        case Heal():
            amount = request.amount
            heal(
                target,
                rng=world.aftermath.generator(),
                dice=amount.dice,
                flat=amount.flat,
                healer=_seated_or_none(world, request.by),
            )
        case GiveTempHp():
            amount = request.amount
            grant_temp_hp(target, max(amount.roll(world.aftermath.generator()), 0))
        case GiveEffect(effect=effect):
            if not isinstance(effect, Effect):
                raise FeatureContractError(
                    f"{source} asked for {effect.name}, which is not an Effect"
                )
            target.effects.apply(effect)
        case Push():
            push(world, target, _seated(world, request.away_from), request.distance_ft)
            loosen_grapples(world, target)
        case Pull():
            pull(world, target, _seated(world, request.toward), request.distance_ft)
            loosen_grapples(world, target)
        case Teleport(square=square):
            teleport(world, target, Cell(square.x, square.y))
            loosen_grapples(world, target)
        case Kill():
            slay(target)
            loosen_grapples(world, target)
        case _:
            assert_never(request)


def _force_save(world: World, source: str, request: ForceSave) -> None:
    """Roll the save for each living target, and queue what its result does."""
    rng = world.aftermath.generator()
    seated = (_seated(world, target) for target in request.targets)
    targets = [target for target in seated if not target.dead]
    imposer = _seated_or_none(world, request.by)
    if imposer is None:
        results = tuple(
            saving_throw(
                target,
                ability=request.ability,
                dc=request.dc,
                rng=rng,
                against=request.against,
                log=world.log,
            )
            for target in targets
        )
    else:
        results = force_save(
            imposer,
            targets,
            ability=request.ability,
            dc=request.dc,
            rng=rng,
            against=request.against,
            damaging=request.damaging,
            log=world.log,
        )
    for target, result in zip(targets, results, strict=True):
        if not result.targeted:
            continue
        failed = result.outcome is SaveOutcome.FAILURE
        consequences = request.on_failure if failed else request.on_success
        for consequence in consequences(target):
            if isinstance(consequence, DealDamage) and not request.damaging:
                raise FeatureContractError(
                    f"{source} forced a save that deals damage and did not say "
                    "ForceSave(damaging=True), which is what a creature Charmed "
                    "by one of its targets is asked about"
                )
            world.aftermath.ask(source, consequence)


def _attack(world: World, source: str, request: MakeAttack) -> None:
    weapon = request.weapon
    if weapon is not None and not isinstance(weapon, Weapon):
        raise FeatureContractError(
            f"{source} asked for an attack with {weapon.name}, which is not a Weapon"
        )
    attacker = _seated(world, request.attacker)
    attack = FollowUpAttack(
        attacker,
        _seated(world, request.target),
        weapon=weapon,
        trigger=_trigger(attacker),
        log=world.log,
        world=world,
    )
    if attack.is_legal():
        attack.execute(rng=world.aftermath.generator())


def _opportunity(world: World, request: MakeOpportunityAttack) -> None:
    """Offer `on_leave_reach`, which whatever forbids or makes an Opportunity
    Attack listens to, for a target that stays on its square."""
    attacker, target = _seated(world, request.attacker), _seated(world, request.target)
    if attacker.is_down or target.dead:
        return
    square = target.position
    ctx = LeaveReachContext(
        creature=attacker, mover=target, origin=square, destination=square
    )
    attacker.dispatch(ON_LEAVE_REACH, ctx)
    apply_pending(ctx, attacker, target)
    ctx.close()


def _move(world: World, source: str, request: MoveUpTo) -> None:
    """Walk the mover, if it has somewhere to go and the Reaction it costs."""
    mover = _seated(world, request.mover)
    spared = request.spared
    allowance = Allowance(
        mover,
        request.distance_ft,
        spared=None
        if spared is None
        else tuple(_seated(world, creature) for creature in spared),
    )
    walk = _granted(world, source, request, mover, allowance)
    if walk is None:
        return
    if not request.reaction:
        with world.aftermath.walking(source):
            walk.execute(rng=world.aftermath.generator())
        return
    # The Reaction and the walk are over before what was asked for already.
    with world.aftermath.walking(source):
        _react(world, source, request, mover, allowance)


def _react(
    world: World, source: str, request: MoveUpTo, mover: Creature, allowance: Allowance
) -> None:
    """Take the Reaction, which `on_action` may refuse, and the walk it buys."""
    cost = ActionCost.REACTION
    if not mover.economy.can_spend(cost) or action_refused(mover, source, None, cost):
        return
    # What answered may have spent it, or changed what the walk was planned with.
    walk = _granted(world, source, request, mover, allowance)
    if walk is None or not mover.economy.can_spend(cost):
        return
    mover.economy.spend(cost)
    walk.execute(rng=world.aftermath.generator())
    action_taken(mover, source, None, cost)


def _granted(
    world: World, source: str, request: MoveUpTo, mover: Creature, allowance: Allowance
) -> Walk | None:
    """The legal walk `request` sends `mover` on, or `None`."""
    to = request.to
    if to is None:
        return None
    if isinstance(to, StraightToward):
        target = _seated(world, to.target)
        walk = Approach(mover, target, world=world, allowance=allowance)
        return walk if walk.is_legal() else None
    if not isinstance(to, Heading):
        raise FeatureContractError(
            f"{source} granted a walk to {to!r}, which is neither a "
            "StraightToward nor what a `with:` parameter that moves comes to"
        )
    return to.walk(mover, allowance)


def _trigger(attacker: Creature) -> Trigger | None:
    """The `trigger.*` root `attacker`'s policy reads, off its opportunity
    attack, whose policy is the same; `None` for a creature without one."""
    for source in attacker.dispatcher.sources():
        if isinstance(source, OpportunityAttacks):
            return source.trigger
    return None


def _seated(world: World, combatant: Combatant) -> Creature:
    creature = world.holder(combatant)
    if creature is None:
        raise EngineAssemblyError(
            f"a follow-up names {combatant.name}, which is not in this encounter"
        )
    return creature


def _seated_or_none(world: World, combatant: Combatant | None) -> Creature | None:
    return None if combatant is None else _seated(world, combatant)
