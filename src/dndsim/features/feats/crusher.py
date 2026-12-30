"""Crusher, a General feat (XPHB 203)."""

from typing import ClassVar

from dndsim.core.timeline import Duration, Reset
from dndsim.features.base import Feature
from dndsim.features.feats.crushed import Crushed
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import DamageRolledContext, Push
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import SIZE_ORDER
from dndsim.rules.enums import DamageType

__all__ = ["Crusher"]


class Crusher(Feature):
    """A 5-foot push on a Bludgeoning hit, and Advantage for everyone after a
    Bludgeoning Critical Hit. The Builder applies the Ability Score Increase."""

    __slots__ = ()

    ID = "feat.crusher"
    SOURCE_REF = (
        "XPHB 203",
        "Ability Score Increase. Increase your Strength or Constitution score by 1, "
        "to a maximum of 20. Push. Once per turn, when you hit a creature with an "
        "attack that deals Bludgeoning damage, you can move it 5 feet to an "
        "unoccupied space if the target is no more than one size larger than you. "
        "Enhanced Critical. When you score a Critical Hit that deals Bludgeoning "
        "damage to a creature, attack rolls against that creature have Advantage "
        "until the start of your next turn.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the target is moved straight away from the owner, and not to whichever "
        "unoccupied space the player likes: no `Param` names a square (SQUARE)",
    )
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # After each of the owner's Critical Hits, on the ally's one attack before the
        # owner's next turn, with the foe's bonus and dice: h - h * h more hits,
        # and 39/400 for 1/20 of its Critical Hits' second dice.
        "dealt": lambda at: (
            at.crit
            * (
                (3.5 * at.foe_dice + at.foe_flat)
                * ((21 - at.target_ac + at.foe_to_hit) / 20)
                * (1 - (21 - at.target_ac + at.foe_to_hit) / 20)
                + 3.5 * at.foe_dice * 19 / 400
            )
        ),
    }

    @hook("on_damage_rolled", once_per=Reset.TURN, gate=ID)
    def push(self, ctx: DamageRolledContext) -> R:
        """Push."""
        target = ctx.defender
        if not _bludgeons(ctx):
            return R.SKIPPED
        if SIZE_ORDER[target.size] > SIZE_ORDER[self.owner.size] + 1:
            return R.SKIPPED
        ctx.follow_up(Push(target, self.owner, 5))
        return R.APPLIED

    @hook("on_damage_rolled")
    def enhanced_critical(self, ctx: DamageRolledContext) -> R:
        """Enhanced Critical."""
        if not (ctx.is_critical and _bludgeons(ctx)):
            return R.SKIPPED
        until = Duration.until_start_of_next_turn_of(self.owner.initiative)
        ctx.apply_effect(
            ctx.defender, Crushed(ctx.defender, duration=until, caster=self.owner)
        )
        return R.APPLIED


def _bludgeons(ctx: DamageRolledContext) -> bool:
    return ctx.thrown.amounts().get(DamageType.BLUDGEONING, 0) > 0
