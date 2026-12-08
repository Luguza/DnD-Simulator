"""Uncanny Dodge (XPHB 129)."""

from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.params import FeatureParams
from dndsim.hooks import contexts as c
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["UncannyDodge"]


class UncannyDodge(Feature):
    """Halves an attack roll's damage for a Reaction, when the APL answers
    `rogue.uncanny_dodge`. `hit_by` is the attacker whose hit is landing."""

    __slots__ = ("hit_by",)
    ID = "rogue.uncanny_dodge"
    source_ref = (
        "XPHB 129",
        "When an attacker that you can see hits you with an attack roll, you "
        "can take a Reaction to halve the attack's damage against you (round "
        "down).",
    )
    APPROXIMATED = (
        "every attacker is one you can see, because no creature can be asked "
        "what it sees (ROADMAP.md § The W0 debt register #39)",
    )

    def __init__(self, owner: Creature, params: FeatureParams) -> None:
        super().__init__(owner, params)
        self.hit_by: c.Combatant | None = None

    @hook("on_hit_taken")
    def hit(self, ctx: c.HitContext) -> R:
        # Trap: on_incoming_damage cannot ask whether a hit dealt it.
        self.hit_by = ctx.attacker
        return R.SKIPPED

    @hook("on_incoming_damage", costs=ActionCost.REACTION, gate="rogue.uncanny_dodge")
    def dodge(self, ctx: c.IncomingDamageContext) -> R:
        if ctx.attacker is None or ctx.attacker is not self.hit_by:
            return R.SKIPPED
        ctx.halve("Uncanny Dodge")
        return R.APPLIED

    @hook("on_incoming_damage", order=1)
    def landed(self, ctx: c.IncomingDamageContext) -> R:
        self.hit_by = None
        return R.SKIPPED
