"""`Transformed`, the state Celestial Revelation leaves (XPHB 186)."""

from typing import ClassVar, Final

from dndsim.core.timeline import Duration, Reset
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.hooks.contexts import (
    Amount,
    AttackResolvedContext,
    DealDamage,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["OPTIONS", "RADIANCE", "SHROUD", "WINGS", "Transformed"]

WINGS: Final = "heavenly_wings"
RADIANCE: Final = "inner_radiance"
SHROUD: Final = "necrotic_shroud"

OPTIONS: Final = {
    WINGS: DamageType.RADIANT,
    RADIANCE: DamageType.RADIANT,
    SHROUD: DamageType.NECROTIC,
}
"""The type of each transformation's extra damage, by the name a policy gives it."""


class Transformed(Effect):
    """The transformation `option`, for a minute. The save that Necrotic Shroud
    forces is `Transform`'s."""

    __slots__ = ("creature", "option")

    ID = "species.aasimar.transformed"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 186",
        "The transformation lasts for 1 minute or until you end it (no action "
        "required). Once on each of your turns before the transformation ends, you can "
        "deal extra damage to one target when you deal damage to it with an attack or "
        "a spell. The extra damage equals your Proficiency Bonus, and the extra "
        "damage's type is either Necrotic for Necrotic Shroud or Radiant for Heavenly "
        "Wings and Inner Radiance. Heavenly Wings. Two spectral wings sprout from your "
        "back temporarily. Until the transformation ends, you have a Fly Speed equal "
        "to your Speed. Inner Radiance. Searing light temporarily radiates from your "
        "eyes and mouth. For the duration, you shed Bright Light in a 10-foot radius "
        "and Dim Light for an additional 10 feet, and at the end of each of your "
        "turns, each creature within 10 feet of you takes Radiant damage equal to your "
        "Proficiency Bonus.",
    )

    def __init__(self, owner: Creature, option: str) -> None:
        super().__init__(owner, duration=Duration.minutes(1), caster=owner)
        self.creature = owner
        self.option = option

    @property
    def fly_speed_ft(self) -> int:
        """Heavenly Wings: the Speed of the stat block, which changes as Speed does."""
        return self.creature.stats.speed_ft if self.option == WINGS else 0

    @hook("on_attack_resolved", once_per=Reset.OWN_TURN)
    def smite(self, ctx: AttackResolvedContext) -> R:
        """Deals it after the first attack of the owner's turn that dealt damage to
        a target that lives."""
        me, target = self.creature, ctx.defender
        if not (me.on_own_turn and ctx.damage_dealt):
            return R.SKIPPED
        if not isinstance(target, Creature) or target.dead:
            return R.SKIPPED
        amount = Amount(flat=me.proficiency_bonus)
        ctx.follow_up(DealDamage(target, amount, OPTIONS[self.option], me))
        return R.APPLIED

    @hook("on_turn_end")
    def sear(self, ctx: TurnContext) -> R:
        """Inner Radiance: deals it to each creature near, the owner's allies too."""
        me = self.creature
        near = me.within(10) if self.option == RADIANCE else ()
        for one in near:
            amount = Amount(flat=me.proficiency_bonus)
            ctx.follow_up(DealDamage(one, amount, DamageType.RADIANT, me))
        return R.APPLIED if near else R.SKIPPED
