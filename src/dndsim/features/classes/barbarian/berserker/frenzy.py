"""Frenzy (XPHB 54)."""

from dndsim.core.dice import Dice
from dndsim.core.timeline import Reset
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.reckless import Reckless
from dndsim.hooks.contexts import HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["Frenzy"]


class Frenzy(Feature):
    """Extra d6s on the first Strength hit of a turn whose Reckless Attack was
    used in a Rage."""

    __slots__ = ()

    ID = "barbarian.berserker.frenzy"
    CLASS = "Barbarian"
    SUBCLASS = "Berserker"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 54",
        "If you use Reckless Attack while your Rage is active, you deal extra damage "
        "to the first target you hit on your turn with a Strength-based attack. To "
        "determine the extra damage, roll a number of d6s equal to your Rage Damage "
        "bonus, and add them together. The damage has the same type as the weapon or "
        "Unarmed Strike used for the attack.",
    )
    # No profile: a rider on one hit.
    EXPECTATION = {
        # 2d6, 3d6 from level 9 and 4d6 from 16, on the trial's one attack a round,
        # which misses if both d20s do and is a Critical Hit 39 times in 400.
        "dealt": lambda at: (
            3.5
            * (2 + (at.level >= 9) + (at.level >= 16))
            * (
                1
                - ((at.target_ac - 1 - at.strength - at.proficiency) / 20) ** 2
                + 39 / 400
            )
        ),
    }

    # Reckless Attack comes with the first attack roll, so no Strength hit of the
    # turn is before it, and the first that qualifies is the first.
    @hook("on_hit", once_per=Reset.OWN_TURN)
    def frenzy(self, ctx: HitContext) -> R:
        """Adds them."""
        me = self.creature
        if not me.on_own_turn or ctx.attack.ability is not Ability.STRENGTH:
            return R.SKIPPED
        reckless = Reckless.of(me)
        if reckless is None or reckless.rage is None:
            return R.SKIPPED
        ctx.damage.add(dice=Dice(reckless.rage.bonus, 6))
        return R.APPLIED
