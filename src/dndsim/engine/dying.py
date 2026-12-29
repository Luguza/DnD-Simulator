"""Dropping to 0 hit points, death saving throws, stabilising, and death.

The rules are XPHB, "Dropping to 0 Hit Points", under its headings Instant
Death, Falling Unconscious, Death Saving Throws, Rolling 1 or 20, Damage at 0
Hit Points and Stabilizing a Character; that only a player character makes
death saving throws is DESIGN.md § Context, "What 'runs dry' means".
`docs/decisions.md` § w1j has the rulings.
"""

from typing import Final, NamedTuple

from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.d20 import ability_check, settle, throw
from dndsim.engine.healing import Downed, heal
from dndsim.engine.observers import observe
from dndsim.hooks.contexts import (
    DeathSaveContext,
    KillContext,
    ReducedToZeroContext,
    SaveResolvedContext,
    StabilizeContext,
)
from dndsim.hooks.definitions import (
    ON_DEATH_SAVE,
    ON_KILL,
    ON_OBSERVED_DROP,
    ON_OBSERVED_TEST,
    ON_OBSERVED_TEST_RESOLVED,
    ON_REDUCED_TO_ZERO,
    ON_SAVE_RESOLVED,
    ON_STABILIZE,
)
from dndsim.rules.constants import (
    DEATH_SAVE_DC,
    NATURAL_ONE,
    NATURAL_TWENTY,
)
from dndsim.rules.enums import Ability

__all__ = [
    "DROPPED",
    "MEDICINE",
    "STABILIZE_DC",
    "DeathSaveResult",
    "damaged_at_zero",
    "death_save",
    "dropped_to_zero",
    "dying",
    "slay",
    "stabilize",
]

DROPPED: Final = "dropped"
"""`(DROPPED, attacker, creature, dead)`, at every level: `creature` is at 0
hit points and nothing prevented it, `dead` whether it died outright; written
to the log the creature's effect store holds."""

MEDICINE: Final = "medicine"
"""The skill a stabilising check is made with, as `AbilityCheckContext.skill`
spells it."""

STABILIZE_DC: Final = 10
"""The DC of the Wisdom (Medicine) check that stabilises a dying creature."""


class DeathSaveResult(NamedTuple):
    """What one death saving throw rolled, and the tally it left.

    `successes` and `failures` are read after the roll is counted, so a save
    that stabilised, revived or killed the creature reports the tally that did
    it rather than the reset that followed.
    """

    natural: int
    total: int
    successes: int
    failures: int
    changed_by: tuple[str, ...] = ()


def _refusal(stage: str, instead: str) -> str:
    return f"vetoed at {stage}, which cannot be called off. {instead}"


_ZERO_REFUSAL: Final = _refusal(
    "on_reduced_to_zero",
    "A feature that keeps its owner up calls ctx.prevent().",
)
_KILL_REFUSAL: Final = _refusal(
    "on_kill", "The creature has already dropped; on_kill only reports it."
)
_STABILIZE_REFUSAL: Final = _refusal(
    "on_stabilize", "The creature is already Stable when it fires."
)


def dropped_to_zero(
    creature: Creature, *, attacker: Creature | None, overflow: int
) -> None:
    """Settle a creature that damage has just reduced to 0 hit points.

    `overflow` is the damage left after its hit points ran out. Called by
    `land_damage()` with the creature's hit points already at 0, which is
    what `on_reduced_to_zero` handlers read; `ctx.prevent()` leaves it with
    hit points instead, and then nothing below happens.
    """
    zero = ReducedToZeroContext(defender=creature, attacker=attacker, overflow=overflow)
    creature.dispatch(ON_REDUCED_TO_ZERO, zero)
    observe(ON_OBSERVED_DROP, zero, creature, still=lambda: not zero.prevented)
    settle(zero, _ZERO_REFUSAL, creature, attacker)
    kept = zero.hit_points_left
    zero.close()
    if kept:
        creature.hp = min(kept, creature.max_hp)
        return

    if not creature.player_character or overflow >= creature.max_hp:
        creature.die()
    else:
        creature.effects.apply(Downed(creature))
    for effect in tuple(creature.effects):
        effect.holder_fell()
    _write_dropped(creature, attacker)

    if attacker is not None:
        kill = KillContext(killer=attacker, victim=creature)
        attacker.dispatch(ON_KILL, kill)
        settle(kill, _KILL_REFUSAL, attacker, creature)
        kill.close()


def slay(creature: Creature) -> None:
    """Kill `creature` outright, whatever its hit points: it has none left,
    and nothing keeps it up."""
    if creature.dead:
        return
    creature.hp = 0
    creature.die()
    _write_dropped(creature, None)


def _write_dropped(creature: Creature, attacker: Creature | None) -> None:
    log = creature.effects.log
    if log is not None:
        log.write(
            (
                DROPPED,
                None if attacker is None else attacker.name,
                creature.name,
                creature.dead,
            )
        )


def damaged_at_zero(creature: Creature, amount: int, *, critical: bool) -> None:
    """Count damage taken by a creature already at 0 hit points.

    Nothing happens to a creature that is already dead, and one that makes no
    death saving throws dies.
    """
    if creature.dead:
        return
    if not creature.player_character or amount >= creature.max_hp:
        creature.die()
        return
    creature.fail_death_save(2 if critical else 1)


def death_save(creature: Creature, *, rng: Rng) -> DeathSaveResult:
    """Roll one death saving throw for a dying creature, and count it.

    Raises `ValueError` for a creature that is not dying: one with hit points,
    one that is Stable or dead, or one that does not make death saving throws.
    """
    if not dying(creature):
        raise ValueError(f"{creature!r} is not dying and makes no death saving throw")
    with one_event(creature):
        return _death_save(creature, rng)


def _death_save(creature: Creature, rng: Rng) -> DeathSaveResult:
    log = creature.effects.log
    began = 0 if log is None else log.mark()
    rolling = DeathSaveContext(creature=creature)
    creature.dispatch(ON_DEATH_SAVE, rolling)
    observe(ON_OBSERVED_TEST, rolling, creature)
    settle(
        rolling,
        _refusal(
            "on_death_save",
            "A feature that means to change a death saving throw grants "
            "advantage or adds to the total through ctx.bonus.",
        ),
        creature,
    )
    roll = throw(rolling, 0, rng)
    resolved = SaveResolvedContext(
        creature=creature, ability=None, dc=DEATH_SAVE_DC, roll=roll
    )
    creature.dispatch(ON_SAVE_RESOLVED, resolved)
    observe(ON_OBSERVED_TEST_RESOLVED, resolved, creature)
    settle(
        resolved,
        _refusal(
            "on_save_resolved",
            "A feature that means to change a death saving throw changes "
            "ctx.roll or declares the result.",
        ),
        creature,
    )
    roll.settle()
    resolved.close()

    # Not who answers what the save leads to: hit points, or being Stable.
    changed_by = () if log is None else log.since(began)
    natural = roll.natural
    successes = creature.death_save_successes
    failures = creature.death_save_failures
    if natural == NATURAL_TWENTY and not resolved.forced_failure:
        heal(creature, rng=rng, flat=1)
    elif resolved.succeeded:
        successes += 1
        if creature.succeed_death_save():
            _announce_stable(creature)
    else:
        creature.fail_death_save(2 if natural == NATURAL_ONE else 1)
        failures = creature.death_save_failures
    return DeathSaveResult(natural, roll.total, successes, failures, changed_by)


def stabilize(helper: Creature, creature: Creature, *, rng: Rng) -> bool:
    """`helper` makes the DC 10 Wisdom (Medicine) check to stabilise `creature`,
    and returns whether it succeeded.

    Raises `ValueError` when `creature` is not dying, as `death_save()` does.
    """
    if not dying(creature):
        raise ValueError(f"{creature!r} is not dying and cannot be stabilised")
    with one_event(helper):
        check = ability_check(
            helper,
            Ability.WISDOM,
            skill=MEDICINE,
            dc=STABILIZE_DC,
            rng=rng,
            among=(creature,),
        )
        if not check.succeeded:
            return False
        creature.stabilize()
        _announce_stable(creature)
        return True


def dying(creature: Creature) -> bool:
    """At 0 hit points, neither Stable nor dead, and making death saves."""
    return (
        creature.hp <= 0
        and not creature.dead
        and not creature.stable
        and creature.player_character
    )


def _announce_stable(creature: Creature) -> None:
    stable = StabilizeContext(creature=creature)
    creature.dispatch(ON_STABILIZE, stable)
    settle(stable, _STABILIZE_REFUSAL, creature)
    stable.close()
