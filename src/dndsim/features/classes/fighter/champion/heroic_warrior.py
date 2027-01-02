"""Heroic Warrior (XPHB 96)."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.features.heroic_inspiration import HeroicInspiration
from dndsim.hooks.contexts import TurnContext
from dndsim.hooks.decorator import R, hook

__all__ = ["HeroicWarrior"]


class HeroicWarrior(Feature):
    """Heroic Inspiration at the start of each of the owner's turns, and the ids
    that say what to expend it on."""

    __slots__ = ()

    ID = "fighter.champion.heroic_warrior"
    CLASS = "Fighter"
    SUBCLASS = "Champion"
    LEVEL = 10
    SOURCE_REF = (
        "XPHB 96, 368",
        "The thrill of battle drives you toward victory. During combat, you can give "
        "yourself Heroic Inspiration whenever you start your turn without it. Heroic "
        "Inspiration. If you (a player character) have Heroic Inspiration, you can "
        "expend it to reroll any die immediately after rolling it, and you must use "
        "the new roll.",
    )
    # No profile: no key is one roll made again.
    EXPECTATION = {
        # The trial's one attack a turn, made again on every miss: h + (1 - h) * h.
        "hit": lambda at: _hit(at) * (2 - _hit(at)),
        "dealt": lambda at: (1 - _hit(at)) * (_hit(at) * (7 + at.strength) + 7 / 20),
    }

    @classmethod
    def provides(cls) -> frozenset[str]:
        """Those ids."""
        return super().provides() | HeroicInspiration.gates()

    @hook("on_turn_start")
    def inspire(self, ctx: TurnContext) -> R:
        """Gives it, unless the owner has it."""
        held = self.creature.effects
        if any(isinstance(effect, HeroicInspiration) for effect in held):
            return R.SKIPPED
        ctx.apply_effect(self.owner, HeroicInspiration(self.owner))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
