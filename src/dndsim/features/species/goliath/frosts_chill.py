"""Frost's Chill, the boon of a Frost Giant's descendant (XPHB 192)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.mastery.slow import Slowed
from dndsim.features.species.goliath.giant_ancestry import has_use, spend_use, struck
from dndsim.hooks.contexts import Amount, AttackResolvedContext, DealDamage
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["Chilled", "FrostsChill"]


class Chilled(Slowed):
    """10 feet less Speed, beside what Slow takes. A creature holds one, whoever
    chilled it, until the last of its deadlines."""

    __slots__ = ()

    ID = "species.goliath.chilled"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 192",
        "reduce its Speed by 10 feet until the start of your next turn.",
    )


class FrostsChill(Feature):
    """1d6 Cold damage and `Chilled` after a hit that dealt damage, for a use."""

    __slots__ = ()

    ID = "species.goliath.frosts_chill"
    LINEAGES = ("Frost Giant",)
    SOURCE_REF = (
        "XPHB 192",
        "Choose one of the following benefits—a supernatural boon from your ancestry; "
        "you can use the chosen benefit a number of times equal to your Proficiency "
        "Bonus, and you regain all expended uses when you finish a Long Rest: Frost's "
        "Chill (Frost Giant). When you hit a target with an attack roll and deal "
        "damage to it, you can also deal 1d6 Cold damage to that target and reduce "
        "its Speed by 10 feet until the start of your next turn.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the Cold damage follows the attack's instead of being dealt with it, so what "
        "halves or reduces the damage of one attack leaves it whole, and a "
        "Concentration is rolled for twice: whether a hit deals damage is known only "
        "once it is dealt (DEALT)",
    )
    # No profile: the damage is one hit's, and `speed` is the feet a creature is left
    # with, where no key takes 10 off whatever it has.
    EXPECTATION = {
        # While the uses last, 1d6 on the turn's one attack, and a second die on a
        # Critical Hit. Nobody moves in a trial.
        "dealt": lambda at: (
            3.5 * (21 - at.target_ac + at.strength + at.proficiency + 1) / 20
        ),
    }

    @hook("on_attack_resolved", gate=ID)
    def chill(self, ctx: AttackResolvedContext) -> R:
        """Deals the damage and leaves `Chilled`."""
        me, target = self.creature, struck(ctx)
        if target is None or not has_use(me):
            return R.SKIPPED
        spend_use(me)
        amount = Amount("2d6" if ctx.outcome.is_critical else "1d6")
        ctx.follow_up(DealDamage(target, amount, DamageType.COLD, me))
        until = Duration.until_start_of_next_turn_of(me.initiative)
        ctx.apply_effect(target, Chilled(target, duration=until, caster=me))
        return R.APPLIED
