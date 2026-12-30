"""Remarkable Athlete (XPHB 96)."""

from dndsim.features.base import Feature
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    AbilityCheckContext,
    AttackResolvedContext,
    InitiativeContext,
    MoveUpTo,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["RemarkableAthlete"]


class RemarkableAthlete(Feature):
    """Advantage on Initiative and Strength (Athletics) checks, and a walk of half
    the owner's Speed after a Critical Hit, which provokes nobody."""

    __slots__ = ()

    ID = "fighter.champion.remarkable_athlete"
    CLASS = "Fighter"
    SUBCLASS = "Champion"
    LEVEL = 3
    PARAMS = (
        Param(
            "walk",
            "where to after a Critical Hit, up to half your Speed; `hold` stays",
            moves=True,
            default="hold",
        ),
    )
    SOURCE_REF = (
        "XPHB 96",
        "Thanks to your athleticism, you have Advantage on Initiative rolls and "
        "Strength (Athletics) checks. In addition, immediately after you score a "
        "Critical Hit, you can move up to half your Speed without provoking "
        "Opportunity Attacks.",
    )
    EXPECTATION = (
        "Initiative, a skill and movement: the order of a trial is fixed, and nobody "
        "makes a check or walks in one"
    )

    @hook("on_initiative_roll")
    def initiative(self, ctx: InitiativeContext) -> R:
        """Advantage on Initiative rolls."""
        ctx.grant_advantage(self.ID)
        return R.APPLIED

    @hook("on_ability_check")
    def athletics(self, ctx: AbilityCheckContext) -> R:
        """Advantage on Strength (Athletics) checks."""
        if ctx.ability is not Ability.STRENGTH or ctx.skill != "athletics":
            return R.SKIPPED
        ctx.grant_advantage(self.ID)
        return R.APPLIED

    @hook("on_attack_resolved", gate=ID)
    def move(self, ctx: AttackResolvedContext) -> R:
        """The walk, on anybody's turn."""
        me, where = self.creature, ctx.choices["walk"]
        feet = me.speed_ft // 2
        if not ctx.outcome.is_critical or where is None or not feet:
            return R.SKIPPED
        ctx.follow_up(MoveUpTo(me, feet, where))
        return R.APPLIED
