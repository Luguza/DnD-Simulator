"""What the engine's D20 Tests share: the bag of modifiers summed, the d20
thrown, a dispatch settled, and the ability check. Why these are extracted, and
which copy stays inline, is `docs/decisions.md` § w1j.
"""

from typing import NamedTuple

from dndsim.core.errors import FeatureContractError
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Holder, apply_pending, one_event
from dndsim.engine.observers import observe
from dndsim.hooks.contexts import (
    UNNAMED,
    AbilityCheckContext,
    Against,
    CheckResolvedContext,
    Context,
    D20Roll,
    D20TestContext,
    ModifierBag,
)
from dndsim.hooks.definitions import (
    ON_ABILITY_CHECK,
    ON_CHECK_RESOLVED,
    ON_OBSERVED_TEST,
    ON_OBSERVED_TEST_RESOLVED,
)
from dndsim.rules.enums import Ability, Sense

__all__ = [
    "CheckResult",
    "ability_check",
    "check_bonus",
    "check_resolved",
    "modifier_total",
    "settle",
    "throw",
]


class CheckResult(NamedTuple):
    """What one ability check did: whether it succeeded, and its total."""

    succeeded: bool
    total: int


def modifier_total(bag: ModifierBag, rng: Rng) -> int:
    """A bag of modifiers as one number, its dice — Bless's `1d4` — drawn
    from `rng`, which must be the generator the roll itself uses."""
    total = 0
    for modifier in bag:
        total += modifier.flat
        if modifier.dice is not None:
            total += modifier.dice.roll(rng)
    return total


def throw(test: D20TestContext, modifier: int, rng: Rng) -> D20Roll:
    """Throw the d20 of a test whose hook before the roll has been settled,
    with `modifier` and what its handlers added, and close `test`.

    The bonus dice are drawn before the d20."""
    bonus = modifier_total(test.bonus, rng)
    test.close()
    roll = test.roll
    roll.throw(rng, test._advantage, modifier + bonus)
    return roll


def settle(ctx: Context, refusal: str, *among: Holder | None) -> None:
    """Apply what the dispatch queued and refuse a veto.

    `refusal` is the error's explanation, after the veto's reason: what the
    sequence cannot honour, and what a feature should do instead. `among` is
    the event's participants, for `apply_pending()`. The caller closes the
    context once it has read it.
    """
    apply_pending(ctx, *among)
    if ctx.vetoed:
        raise FeatureContractError(f"{ctx.veto_reason} {refusal}")


def ability_check(
    creature: Creature,
    ability: Ability,
    *,
    skill: str,
    dc: int,
    rng: Rng,
    among: tuple[Holder | None, ...] = (),
    against: Against = UNNAMED,
    requires: Sense | None = None,
) -> CheckResult:
    """Roll one ability check for `creature`, between `on_ability_check` and
    `on_check_resolved`.

    The total is the d20, `check_bonus()` and what handlers added. `among` is
    the event's other participants, for `settle()`, `against` what the check is
    against, and `requires` the sense it cannot be made without. Raises
    `FeatureContractError` on a veto."""
    with one_event(creature):
        check = AbilityCheckContext(
            creature=creature,
            ability=ability,
            skill=skill,
            dc=dc,
            against=against,
            requires=requires,
        )
        creature.dispatch(ON_ABILITY_CHECK, check)
        observe(ON_OBSERVED_TEST, check, creature)
        settle(
            check,
            "vetoed at on_ability_check, which cannot be called off. A feature "
            "that means to change a check grants advantage or adds to the total "
            "through ctx.bonus.",
            creature,
            *among,
        )
        roll = throw(check, check_bonus(creature, ability, skill), rng)
        resolved = CheckResolvedContext(
            creature=creature,
            ability=ability,
            skill=skill,
            dc=dc,
            roll=roll,
            against=against,
            requires=requires,
        )
        check_resolved(creature, resolved, *among)
        return CheckResult(resolved.succeeded, roll.total)


def check_resolved(
    creature: Creature, resolved: CheckResolvedContext, *among: Holder | None
) -> None:
    """Dispatch `on_check_resolved` over a check's or an Initiative's roll,
    and settle it."""
    creature.dispatch(ON_CHECK_RESOLVED, resolved)
    observe(ON_OBSERVED_TEST_RESOLVED, resolved, creature)
    settle(
        resolved,
        "vetoed at on_check_resolved, which cannot be called off: the roll has "
        "been made. A feature that means to change it does so through "
        "ctx.roll, or declares ctx.succeed() or ctx.fail().",
        creature,
        *among,
    )
    resolved.roll.settle()
    resolved.close()


def check_bonus(creature: Creature, ability: Ability, skill: str) -> int:
    """What `creature` adds to a check of `ability` with `skill` before any
    handler: the ability modifier, and the Proficiency Bonus with a skill it
    has, twice with one it has Expertise in."""
    bonus, stats = creature.modifier(ability), creature.stats
    if skill in stats.skills:
        times = 2 if skill in stats.expertise else 1
        bonus += times * creature.proficiency_bonus
    return bonus
