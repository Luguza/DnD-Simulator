"""Uncanny Dodge (XPHB 129). `docs/decisions.md` § w3d."""

from dndsim.features.base import Feature
from dndsim.features.perturbation import Halved, Perturbation
from dndsim.hooks.contexts import IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["UncannyDodge"]


class UncannyDodge(Feature):
    """A Reaction that halves a hit's damage, when the owner's policy says so."""

    __slots__ = ()

    ID = "rogue.uncanny_dodge"
    CLASS = "Rogue"
    LEVEL = 5
    SOURCE_REF = (
        "XPHB 129",
        "When an attacker that you can see hits you with an attack roll, you can "
        "take a Reaction to halve the attack's damage against you (round down).",
    )
    BUFF_PROFILE = Perturbation(damage_taken=Halved())
    EXPECTATION = {
        # One Reaction a round, and at most two hits to spend it on; of d6s,
        # rounding down keeps off 1/4 more than half.
        "taken": lambda at: (
            -(
                (1 - (1 - (hits := (21 - at.own_ac + at.foe_to_hit) / 20)) ** 2)
                * ((3.5 * at.foe_dice * (1 + 1 / 20 / hits) + at.foe_flat) / 2 + 1 / 4)
            )
        ),
    }

    @hook("on_incoming_damage", costs=ActionCost.REACTION, gate=ID)
    def dodge(self, ctx: IncomingDamageContext) -> R:
        """Halves the damage of a hit by an attacker in sight."""
        attacker = ctx.attacker
        if attacker is None or not ctx.is_hit:
            return R.SKIPPED
        if not self.creature.can_see(attacker):
            return R.SKIPPED
        ctx.halve("Uncanny Dodge halves the attack's damage")
        return R.APPLIED
