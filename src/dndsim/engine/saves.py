"""The saving-throw sequence.

**force -> roll -> resolved -> compare**, with the DC's side dispatched once for
the whole set of targets and the roll's two hooks once per target.

Sources:

- 8 + the ability modifier + the proficiency bonus — XPHB, "Spells" -> Spell
  Save DC (`rules/constants.py`)
- the save succeeds when the total equals or beats the DC — XPHB, "D20 Tests"
  -> Saving Throws
- a natural 20 does not succeed on its own and a natural 1 does not fail on its
  own — the same entry (`docs/decisions.md` § w1g)
- half damage on a successful save, in the halvings step of `engine/damage.py`
  — `docs/decisions.md` § w1g; a feature that changes the share, § w3r
- the proficiency bonus on a save the creature is proficient in — XPHB, "D20
  Tests" -> Saving Throws; `docs/decisions.md` § w2f
"""

from collections.abc import Mapping, Sequence
from typing import Final, NamedTuple

from dndsim.core.log import EventLog
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import one_event
from dndsim.engine.d20 import modifier_total, settle, throw
from dndsim.engine.damage import FRESH_DAMAGE, DamageContexts, resolve_damage
from dndsim.engine.observers import observe
from dndsim.hooks.contexts import (
    NO_BYPASS,
    UNNAMED,
    Against,
    Bypass,
    Favour,
    ForcedSaveContext,
    SaveResolvedContext,
    SavingThrowContext,
)
from dndsim.hooks.definitions import (
    ON_FORCED_SAVE,
    ON_OBSERVED_TEST,
    ON_OBSERVED_TEST_RESOLVED,
    ON_SAVE_RESOLVED,
    ON_SAVING_THROW,
)
from dndsim.rules.constants import SPELL_SAVE_DC_BASE
from dndsim.rules.enums import Ability, DamageShare, DamageType, SaveOutcome

__all__ = [
    "SAVE",
    "SaveResult",
    "force_save",
    "save_bonus",
    "save_dc",
    "save_for_half",
    "saving_throw",
]

SAVE: Final = "save"
"""`(SAVE, creature, ability, dc, total, outcome)`, at every level: one saving
throw as it resolved, a declared success included."""

HALVED_BY_SAVE: Final = "the saving throw halves it"
"""The reason `save_for_half()` records beside its halving in the ledger."""


class SaveResult(NamedTuple):
    """What one saving throw did: how it resolved, and against what.

    `forced_by` is every reason a handler gave for declaring this save a
    success, in the order they were claimed. A claim is recorded whether or not
    the dice had already made the DC. `damage_share` is how much of the damage
    the creature takes, for a save that halves it, and otherwise `None`.
    `targeted` is off for a creature a handler took out of what forced the save:
    it rolled nothing and nothing happens to it, so its outcome reads as a
    success with no damage.
    """

    outcome: SaveOutcome
    total: int
    dc: int
    forced_by: tuple[str, ...] = ()
    damage_share: DamageShare | None = None
    targeted: bool = True


def save_dc(creature: Creature, ability: Ability) -> int:
    """The DC of a save `creature` forces, from the ability it imposes it with.

    `ability` is the imposer's spellcasting ability, which is not the ability
    the target saves with.
    """
    return SPELL_SAVE_DC_BASE + creature.proficiency_bonus + creature.modifier(ability)


def save_bonus(creature: Creature, ability: Ability) -> int:
    """What `creature` adds to a saving throw of `ability` before any handler:
    the ability modifier, and the proficiency bonus for a save it is
    proficient in. Why this is a function is `docs/decisions.md` § w1g.
    """
    if ability in creature.stats.saving_throws:
        return creature.modifier(ability) + creature.proficiency_bonus
    return creature.modifier(ability)


def saving_throw(
    creature: Creature,
    *,
    ability: Ability,
    dc: int,
    rng: Rng,
    imposed_by: Creature | None = None,
    against: Against = UNNAMED,
    halves_damage: bool = False,
    favours: Sequence[Favour] = (),
    dc_changed_by: tuple[str, ...] = (),
    log: EventLog | None = None,
) -> SaveResult:
    """Roll one saving throw for `creature` and return how it resolved.

    `imposed_by` is whoever forced it, for the handlers that read it; a save
    nothing in the encounter imposed — a trap, a hazard — passes `None`.
    `against` is what the save is against, for the same handlers, and
    `halves_damage` whether a success halves the damage it is made against.
    `favours` is the Advantage and Disadvantage the imposer's handlers gave
    this save, and `dc_changed_by` whose bonuses are in `dc`. `log`, when given,
    is written a `SAVE` record.
    """
    with one_event(creature):
        return _saving_throw(
            creature,
            ability=ability,
            dc=dc,
            rng=rng,
            imposed_by=imposed_by,
            against=against,
            halves_damage=halves_damage,
            favours=favours,
            dc_changed_by=dc_changed_by,
            log=log,
        )


def _saving_throw(
    creature: Creature,
    *,
    ability: Ability,
    dc: int,
    rng: Rng,
    imposed_by: Creature | None,
    against: Against,
    halves_damage: bool,
    favours: Sequence[Favour],
    dc_changed_by: tuple[str, ...],
    log: EventLog | None,
) -> SaveResult:
    began = 0 if log is None else log.mark()
    rolling = SavingThrowContext(
        creature=creature,
        ability=ability,
        dc=dc,
        imposed_by=imposed_by,
        against=against,
        halves_damage=halves_damage,
    )
    for favour in favours:
        rolling.stamp(favour.source, None)
        if favour.advantage:
            rolling.grant_advantage(favour.reason)
        else:
            rolling.impose_disadvantage(favour.reason)
    rolling.stamp(None, None)
    creature.dispatch(ON_SAVING_THROW, rolling)
    observe(ON_OBSERVED_TEST, rolling, creature)
    settle(rolling, _refusal("on_saving_throw"), creature, imposed_by)
    roll = throw(rolling, save_bonus(creature, ability), rng)

    resolved = SaveResolvedContext(
        creature=creature,
        ability=ability,
        dc=dc,
        roll=roll,
        against=against,
        halves_damage=halves_damage,
    )
    creature.dispatch(ON_SAVE_RESOLVED, resolved)
    observe(ON_OBSERVED_TEST_RESOLVED, resolved, creature)
    settle(resolved, _refusal("on_save_resolved"), creature, imposed_by)
    roll.settle()
    resolved.close()
    outcome = SaveOutcome.SUCCESS if resolved.succeeded else SaveOutcome.FAILURE
    total = roll.total
    if log is not None:
        named = (*dc_changed_by, *(favour.source for favour in favours))
        log.credit(
            (SAVE, creature.name, ability, dc, total, outcome), began, named=named
        )
    return SaveResult(
        outcome=outcome,
        total=total,
        dc=dc,
        forced_by=resolved.forced_by,
        damage_share=resolved.damage_share,
    )


def force_save(
    imposer: Creature,
    targets: Sequence[Creature],
    *,
    ability: Ability,
    dc: int,
    rng: Rng,
    against: Against = UNNAMED,
    halves_damage: bool = False,
    damaging: bool = False,
    log: EventLog | None = None,
) -> tuple[SaveResult, ...]:
    """Make each of `targets` save against `dc`, and return one result each.

    `on_forced_save` fires once for the whole set rather than once per target,
    and a bonus to the DC applies to every save; with no targets it does not
    fire at all.
    `dc` is the imposer's own — `save_dc()` derives a spellcaster's, and a
    monster's is printed. `against` is what the save is against, and
    `halves_damage` whether a success halves the damage: pass each result's
    `damage_share` to `save_for_half()`. `damaging` is whether it deals damage
    at all, which one that halves it does.
    `log` is handed to each `saving_throw()`.
    """
    if not targets:
        # Nobody is forced to save, so the imposer's hook does not fire: a
        # handler on it can carry a `once_per` budget or an action cost.
        return ()
    with one_event(imposer):
        forced = ForcedSaveContext(
            creature=imposer,
            chosen=tuple(targets),
            ability=ability,
            dc=dc,
            against=against,
            halves_damage=halves_damage,
            damaging=damaging or halves_damage,
        )
        imposer.dispatch(ON_FORCED_SAVE, forced)
        settle(forced, _refusal("on_forced_save"), imposer, *targets)
        dc_bonus = modifier_total(forced.dc_bonus, rng)
        dc_changed_by = tuple(bonus.source for bonus in forced.dc_bonus)
        favours = forced.favours
        still = forced.targets
        spared = SaveResult(
            SaveOutcome.SUCCESS,
            0,
            dc + dc_bonus,
            forced.dropped_by,
            DamageShare.NONE if halves_damage else None,
            targeted=False,
        )
        forced.close()
        return tuple(
            saving_throw(
                target,
                ability=ability,
                dc=dc + dc_bonus,
                rng=rng,
                imposed_by=imposer,
                against=against,
                halves_damage=halves_damage,
                favours=[favour for favour in favours if favour.target is target],
                dc_changed_by=dc_changed_by,
                log=log,
            )
            if any(target is each for each in still)
            else spared
            for target in targets
        )


def save_for_half(
    defender: Creature,
    amounts: Mapping[DamageType, int],
    *,
    rng: Rng,
    share: DamageShare,
    attacker: Creature | None = None,
    contexts: DamageContexts = FRESH_DAMAGE,
    bypass: Bypass = NO_BYPASS,
    log: EventLog | None = None,
) -> int:
    """Deal the `share` of `amounts` that `defender`'s save left it.

    A share of `NONE` is no damage at all, so nothing is dispatched. The
    halving is applied in `engine/damage.py`'s halvings step
    (`docs/decisions.md` § w1g). `bypass`, the defences the damage ignores, and
    `log` are handed to `resolve_damage()`.
    """
    if share is DamageShare.NONE:
        return 0
    return resolve_damage(
        defender,
        amounts,
        rng=rng,
        attacker=attacker,
        contexts=contexts,
        halved_by=HALVED_BY_SAVE if share is DamageShare.HALF else None,
        bypass=bypass,
        log=log,
    )


def _refusal(stage: str) -> str:
    """The refusal message for a veto at `stage` (`docs/decisions.md` § w1g)."""
    return (
        f"vetoed at {stage}, which the saving-throw sequence cannot honour: a "
        "save either succeeds or fails, and neither describes one that did not "
        "happen. A feature that means to change a save grants advantage, adds "
        "to the total through ctx.bonus, or changes ctx.roll or declares the "
        "result at on_save_resolved."
    )
