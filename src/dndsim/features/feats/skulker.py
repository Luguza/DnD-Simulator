"""Skulker, a General feat (XPHB 208)."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import AbilityCheckContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["Skulker"]


class Skulker(Feature):
    """Blindsight, a sense its owner always has, and Advantage on Dexterity
    (Stealth) checks. The Builder applies the Ability Score Increase."""

    __slots__ = ()

    ID = "feat.skulker"
    SOURCE_REF = (
        "XPHB 208",
        "Ability Score Increase. Increase your Dexterity score by 1, to a maximum of "
        "20. Blindsight. You have Blindsight with a range of 10 feet. Fog of War. You "
        "exploit the distractions of battle, gaining Advantage on any Dexterity "
        "(Stealth) check you make as part of the Hide action during combat. Sniper. "
        "If you make an attack roll while hidden and the roll misses, making the "
        "attack roll doesn't reveal your location.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_miss: no creature is ever hidden, and no Command is the Hide action: "
        "Sniper (HIDE)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "every Dexterity (Stealth) check has the Advantage: none says that it is part "
        "of the Hide action (HIDE)",
    )
    # No profile: no key says what a creature sees, or is an ability check.
    EXPECTATION = "Sight and Stealth: everybody in a trial sees everybody"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.blindsight_ft = max(owner.blindsight_ft, 10)

    @hook("on_ability_check")
    def fog_of_war(self, ctx: AbilityCheckContext) -> R:
        """Fog of War."""
        if ctx.ability is not Ability.DEXTERITY or ctx.skill != "stealth":
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED
