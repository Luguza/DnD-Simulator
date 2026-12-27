"""What each kind of follow-up does once the event it was asked in is over.

The kinds are `hooks/contexts.py`'s `FollowUp`. One whose moment has gone, a
dead target or an attack out of reach, does nothing. `docs/decisions.md` § w3t.
"""

from typing import ClassVar, assert_never

from dndsim.actions.attack import Attack
from dndsim.actions.unarmed import loosen_grapples
from dndsim.core.errors import EngineAssemblyError, FeatureContractError
from dndsim.core.geometry import Cell
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import Weapon
from dndsim.engine.damage import resolve_damage
from dndsim.engine.dying import slay
from dndsim.engine.forced_movement import pull, push, teleport
from dndsim.engine.healing import grant_temp_hp, heal
from dndsim.engine.saves import force_save, saving_throw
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
    MakeAttack,
    Pull,
    Push,
    Teleport,
)
from dndsim.rules.enums import ActionCost, SaveOutcome

__all__ = ["FollowUpAttack", "resolve_follow_up"]


class FollowUpAttack(Attack):
    """An attack a handler asked for: no action of its own, not part of the
    Attack action, and made with what is in hand or thrown."""

    __slots__ = ()

    ID: ClassVar[str] = "follow_up_attack"
    COST: ClassVar[ActionCost | None] = None
    EQUIPS: ClassVar[bool] = False
    ATTACK_ACTION: ClassVar[bool] = False


def resolve_follow_up(
    world: World, source: str, request: FollowUp, *, rng: Rng
) -> None:
    """Carry out `request`, which `source` asked for, on `world`'s creatures.

    Raises `EngineAssemblyError` for a creature that is not seated in `world`.
    """
    match request:
        case ForceSave():
            _force_save(world, source, request, rng)
        case MakeAttack():
            _attack(world, source, request, rng)
        case _:
            target = _seated(world, request.target)
            if not target.dead:
                _affect(world, source, request, target, rng)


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
    rng: Rng,
) -> None:
    """Do to the living `target` what `request` asks."""
    match request:
        case DealDamage():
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
                rng=rng,
                dice=amount.dice,
                flat=amount.flat,
                healer=_seated_or_none(world, request.by),
            )
        case GiveTempHp():
            grant_temp_hp(target, max(request.amount.roll(rng), 0))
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
        case _:
            assert_never(request)


def _force_save(world: World, source: str, request: ForceSave, rng: Rng) -> None:
    """Roll the save for each living target, and queue what its result does."""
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
            log=world.log,
        )
    for target, result in zip(targets, results, strict=True):
        failed = result.outcome is SaveOutcome.FAILURE
        consequences = request.on_failure if failed else request.on_success
        for consequence in consequences(target):
            world.aftermath.ask(source, consequence)


def _attack(world: World, source: str, request: MakeAttack, rng: Rng) -> None:
    weapon = request.weapon
    if weapon is not None and not isinstance(weapon, Weapon):
        raise FeatureContractError(
            f"{source} asked for an attack with {weapon.name}, which is not a Weapon"
        )
    attack = FollowUpAttack(
        _seated(world, request.attacker),
        _seated(world, request.target),
        weapon=weapon,
        log=world.log,
        world=world,
    )
    if attack.is_legal():
        attack.execute(rng=rng)


def _seated(world: World, combatant: Combatant) -> Creature:
    creature = world.holder(combatant)
    if creature is None:
        raise EngineAssemblyError(
            f"a follow-up names {combatant.name}, which is not in this encounter"
        )
    return creature


def _seated_or_none(world: World, combatant: Combatant | None) -> Creature | None:
    return None if combatant is None else _seated(world, combatant)
