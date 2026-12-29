"""Cleave, a weapon mastery property (XPHB 214)."""

from dndsim.core.timeline import Reset
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import within_reach
from dndsim.features.base import Feature
from dndsim.features.mastery.cleaving import Cleaving
from dndsim.features.mastery.use import uses
from dndsim.features.params import Param
from dndsim.hooks.contexts import GiveEffect, HitContext, MakeAttack
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Mastery

__all__ = ["Cleave"]


class Cleave(Feature):
    """An attack on a second creature on a melee hit, once per turn."""

    __slots__ = ()

    ID = "mastery.cleave"
    PARAMS = (
        Param(
            "second",
            "whom to attack: the first of these within 5 feet of the creature hit "
            "and within reach",
            selects=True,
            default="enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 214",
        "If you hit a creature with a melee attack roll using this weapon, you can "
        "make a melee attack roll with the weapon against a second creature within "
        "5 feet of the first that is also within your reach. On a hit, the second "
        "creature takes the weapon's damage, but don't add your ability modifier to "
        "that damage unless that modifier is negative. You can make this extra "
        "attack only once per turn.",
    )
    # No profile: `extra_attacks` has no way to say on a hit alone, against a
    # second creature, and without the modifier.
    EXPECTATION = "The extra attack takes a second enemy: a trial has one foe"

    @hook("on_hit", gate=ID, once_per=Reset.TURN)
    def cleave(self, ctx: HitContext) -> R:
        """Asks for the attack, marked by `Cleaving`, once this one is over."""
        creature, weapon = self.creature, ctx.weapon
        if ctx.attack.ranged or not isinstance(weapon, Weapon):
            return R.SKIPPED
        if not uses(creature, ctx.attack, Mastery.CLEAVE):
            return R.SKIPPED
        beside = ctx.defender.within(5)
        for second in ctx.choices["second"]:
            if second in beside and within_reach(creature, second, weapon):
                mark = Cleaving(creature, second, weapon)
                ctx.follow_up(GiveEffect(creature, mark))
                ctx.follow_up(MakeAttack(creature, second, weapon))
                return R.APPLIED
        return R.SKIPPED
