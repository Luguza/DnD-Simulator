"""Giant Ancestry (XPHB 192): the uses, which the six boons spend."""

from typing import Final

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import AttackResolvedContext
from dndsim.rules.enums import RecoveryTrigger

__all__ = ["GIANT_ANCESTRY", "GiantAncestry", "has_use", "spend_use", "struck"]

GIANT_ANCESTRY: Final = "species.goliath.giant_ancestry"
"""The pool of uses."""

_RECOVERY: Final = (Recovery(RecoveryTrigger.LONG_REST, ALL),)


class GiantAncestry(Feature):
    """The pool, which the boon of the owner's giant spends, a feature gated by its
    own id."""

    __slots__ = ()

    ID = GIANT_ANCESTRY
    SOURCE_REF = (
        "XPHB 192",
        "You are descended from Giants. Choose one of the following benefits—a "
        "supernatural boon from your ancestry; you can use the chosen benefit a "
        "number of times equal to your Proficiency Bonus, and you regain all "
        "expended uses when you finish a Long Rest.",
    )
    EXPECTATION = "Nothing by itself: the uses are spent by the boon, its own feature"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        uses = owner.proficiency_bonus
        owner.resources.add(ResourceSpec(self.ID, "Giant Ancestry", uses, _RECOVERY))


def has_use(creature: Creature) -> bool:
    """Whether `creature` has a use of its boon left."""
    return creature.resources.can_spend(GIANT_ANCESTRY)


def spend_use(creature: Creature) -> None:
    """Expend one of the uses, which must be left."""
    creature.resources.spend(GIANT_ANCESTRY)


def struck(ctx: AttackResolvedContext) -> Creature | None:
    """The creature the attack hit and damaged, if it lives."""
    target = ctx.defender
    if not (ctx.outcome.is_hit and ctx.damage_dealt):
        return None
    if not isinstance(target, Creature) or target.dead:
        return None
    return target
