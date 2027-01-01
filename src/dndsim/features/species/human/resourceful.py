"""Resourceful (XPHB 194)."""

from typing import Any

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.hooks.contexts import RestContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Resourceful"]


class Resourceful(Feature):
    """Heroic Inspiration from the start, as after a Long Rest, and after each one,
    and the ids that say what to expend it on."""

    __slots__ = ()

    ID = "species.human.resourceful"
    SOURCE_REF = (
        "XPHB 194, 368",
        "You gain Heroic Inspiration whenever you finish a Long Rest. Heroic "
        "Inspiration. If you (a player character) have Heroic Inspiration, you can "
        "expend it to reroll any die immediately after rolling it, and you must use "
        "the new roll.",
    )
    # No profile: no key is one roll made again.
    EXPECTATION = {
        # The first miss of the trial's one attack a turn, made again: a round's
        # share of (1 - h ** rounds) more attacks.
        "hit": lambda at: _hit(at) * (1 + _again(at)),
        "dealt": lambda at: _again(at) * (_hit(at) * (4.5 + at.strength) + 4.5 / 20),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.effects.apply(HeroicInspiration(owner))

    @classmethod
    def provides(cls) -> frozenset[str]:
        """Those ids."""
        return super().provides() | HeroicInspiration.gates()

    @hook("on_long_rest")
    def inspire(self, ctx: RestContext) -> R:
        """Gives it, unless the owner has it."""
        held = self.creature.effects
        if any(isinstance(effect, HeroicInspiration) for effect in held):
            return R.SKIPPED
        ctx.apply_effect(self.owner, HeroicInspiration(self.owner))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _again(at: Any) -> float:
    """How many attacks a round are made again."""
    return (1 - float(_hit(at) ** at.rounds)) / float(at.rounds)
