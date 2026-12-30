"""Unarmed Fighting, a Fighting Style feat (XPHB 210)."""

from dndsim.actions.unarmed import grips
from dndsim.core.dice import Dice
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import Feature
from dndsim.features.feats.unarmed_damage import strike_with
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import Amount, DamageRollContext, DealDamage, TurnContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["UnarmedFighting"]


class UnarmedFighting(Feature):
    """1d6 or 1d8 for an Unarmed Strike, and 1d4 a turn to a creature the owner
    grapples."""

    __slots__ = ()

    ID = "feat.unarmed_fighting"
    PARAMS = (
        Param(
            "target",
            "whom to hurt: the first of these the owner grapples",
            selects=True,
            default="enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 210",
        "When you hit with your Unarmed Strike and deal damage, you can deal "
        "Bludgeoning damage equal to 1d6 plus your Strength modifier instead of the "
        "normal damage of an Unarmed Strike. If you aren't holding any weapons or a "
        "Shield when you make the attack roll, the d6 becomes a d8. At the start of "
        "each of your turns, you can deal 1d4 Bludgeoning damage to one creature "
        "Grappled by you.",
    )
    # The die in place of the normal 1, with an Unarmed Strike alone; no key
    # says the 1d4.
    BUFF_PROFILE = Perturbation(damage_per_hit=lambda f: Amount(f.die(), -1))
    EXPECTATION = {
        # 1d8 for the normal 1 on a hit, and another 1d8 on a Critical Hit; the
        # trial's owner has empty hands, and grapples nobody.
        "dealt": lambda at: (
            (4.5 - 1) * (21 - at.target_ac + at.strength + at.proficiency) / 20
            + 4.5 / 20
        ),
    }

    def die(self) -> Dice:
        """The die an Unarmed Strike deals with what the owner holds now."""
        armed = any(weapon != UNARMED_STRIKE for weapon in self.creature.held)
        return Dice(1, 6 if armed or self.creature.shield else 8)

    @hook("on_damage_roll")
    def fists(self, ctx: DamageRollContext) -> R:
        """Deals the die instead of the normal damage."""
        return R.APPLIED if strike_with(self.creature, ctx, self.die()) else R.SKIPPED

    @hook("on_turn_start", gate=ID)
    def crush(self, ctx: TurnContext) -> R:
        """Deals 1d4 to a creature Grappled by the owner."""
        held = [grip.target for grip in grips(self.creature)]
        target = next((one for one in ctx.choices["target"] if one in held), None)
        if target is None:
            return R.SKIPPED
        ctx.follow_up(
            DealDamage(target, Amount("1d4"), DamageType.BLUDGEONING, self.owner)
        )
        return R.APPLIED
