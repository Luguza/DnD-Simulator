"""Fire's Burn, the boon of a Fire Giant's descendant (XPHB 192)."""

from typing import ClassVar

from dndsim.features.base import Feature
from dndsim.features.species.goliath.giant_ancestry import has_use, spend_use, struck
from dndsim.hooks.contexts import Amount, AttackResolvedContext, DealDamage
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["FiresBurn"]


class FiresBurn(Feature):
    """1d10 Fire damage after a hit that dealt damage, for a use."""

    __slots__ = ()

    ID = "species.goliath.fires_burn"
    LINEAGES = ("Fire Giant",)
    SOURCE_REF = (
        "XPHB 192",
        "Choose one of the following benefits—a supernatural boon from your ancestry; "
        "you can use the chosen benefit a number of times equal to your Proficiency "
        "Bonus, and you regain all expended uses when you finish a Long Rest: Fire's "
        "Burn (Fire Giant). When you hit a target with an attack roll and deal damage "
        "to it, you can also deal 1d10 Fire damage to that target.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the Fire damage follows the attack's instead of being dealt with it, so what "
        "halves or reduces the damage of one attack leaves it whole, and a "
        "Concentration is rolled for twice: whether a hit deals damage is known only "
        "once it is dealt (DEALT)",
    )
    # No profile: damage on one hit.
    EXPECTATION = {
        # While the uses last, 1d10 on the turn's one attack, and a second die on a
        # Critical Hit.
        "dealt": lambda at: (
            5.5 * (21 - at.target_ac + at.strength + at.proficiency + 1) / 20
        ),
    }

    @hook("on_attack_resolved", gate=ID)
    def burn(self, ctx: AttackResolvedContext) -> R:
        """Deals it."""
        me, target = self.creature, struck(ctx)
        if target is None or not has_use(me):
            return R.SKIPPED
        spend_use(me)
        amount = Amount("2d10" if ctx.outcome.is_critical else "1d10")
        ctx.follow_up(DealDamage(target, amount, DamageType.FIRE, me))
        return R.APPLIED
