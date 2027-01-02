"""Hand of Harm (XPHB 104)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.flurry_of_blows import of_a_flurry
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.features.classes.monk.martial_arts_column import martial_arts_dice
from dndsim.features.classes.monk.mercy.flurry_of_healing_and_harm import spend_use
from dndsim.features.classes.monk.mercy.physicians_touch import has_touch, poisoned
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    Amount,
    AttackResolvedContext,
    DealDamage,
    GiveEffect,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, DamageType

__all__ = ["HandOfHarm"]


class HandOfHarm(Feature):
    """Necrotic damage for a Focus Point after an Unarmed Strike that dealt damage,
    with what Physician's Touch and Flurry of Healing and Harm change."""

    __slots__ = ("dice",)

    ID = "monk.mercy.hand_of_harm"
    CLASS = "Monk"
    SUBCLASS = "Mercy"
    LEVEL = 3
    PARAMS = (
        Param(
            "free",
            "whether a use of Flurry of Healing and Harm goes before a Focus Point",
            default="True",
        ),
    )
    SOURCE_REF = (
        "XPHB 104",
        "Once per turn when you hit a creature with an Unarmed Strike and deal damage, "
        "you can expend 1 Focus Point to deal extra Necrotic damage equal to one roll "
        "of your Martial Arts die plus your Wisdom modifier.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the Necrotic damage follows the strike's instead of being dealt with it, so "
        "what halves or reduces the damage of one attack leaves it whole, and a "
        "Concentration is rolled for twice: whether a hit deals damage is known only "
        "once it is dealt (DEALT)",
    )
    # No profile: damage on one hit.
    EXPECTATION = {
        # On the turn's one attack 1d6, 1d8 from level 5 and 1d10 from 11, and a
        # second die on a Critical Hit.
        "dealt": lambda at: (
            (_die(at) + at.wisdom)
            * (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            + _die(at) / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = martial_arts_dice(tables, owner)

    @hook("on_attack_resolved", once_per=Reset.TURN, gate=ID)
    def harm(self, ctx: AttackResolvedContext) -> R:
        """Deals it to a target that lives, and poisons it with Physician's Touch."""
        me, target, outcome = self.creature, ctx.defender, ctx.outcome
        if ctx.weapon != UNARMED_STRIKE or not (outcome.is_hit and ctx.damage_dealt):
            return R.SKIPPED
        if not isinstance(target, Creature) or target.dead or not self._pay(ctx):
            return R.SKIPPED
        dice = self.dice.doubled() if outcome.is_critical else self.dice
        amount = Amount(dice, me.modifier(Ability.WISDOM))
        ctx.follow_up(DealDamage(target, amount, DamageType.NECROTIC, me))
        if has_touch(me):
            ctx.follow_up(GiveEffect(target, poisoned(me, target)))
        return R.APPLIED

    def _pay(self, ctx: AttackResolvedContext) -> bool:
        me = self.creature
        if ctx.choices["free"] and of_a_flurry(me, ctx.attack) and spend_use(me):
            return True
        if not has_point(me):
            return False
        spend_point(me)
        return True


def _die(at: Any) -> float:
    return float(3.5 + (at.level >= 5) + (at.level >= 11))
