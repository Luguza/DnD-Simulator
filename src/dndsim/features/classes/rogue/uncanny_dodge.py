"""Uncanny Dodge (XPHB 129). `docs/decisions.md` § w3d."""

from typing import ClassVar

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.hooks.contexts import Combatant, HitContext, IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["UncannyDodge"]


class UncannyDodge(Feature):
    """A Reaction that halves a hit's damage, when the owner's policy says so."""

    __slots__ = ("hit_by",)

    ID = "rogue.uncanny_dodge"
    CLASS = "Rogue"
    LEVEL = 5
    SOURCE_REF = (
        "XPHB 129",
        "When an attacker that you can see hits you with an attack roll, you can "
        "take a Reaction to halve the attack's damage against you (round down).",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "an attacker the owner cannot see is dodged too, as nothing can be asked "
        "what it can see (ROADMAP.md § The W0 debt register #39)",
    )

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # Trap: set by the hit because the damage does not say it is a hit's
        # (#89); `forget()` clears it after that damage.
        self.hit_by: Combatant | None = None

    @hook("on_hit_taken")
    def note_hit(self, ctx: HitContext) -> R:
        """Remembers who hit the owner; changes nothing."""
        self.hit_by = ctx.attacker
        return R.SKIPPED

    @hook("on_incoming_damage", costs=ActionCost.REACTION, gate=ID)
    def dodge(self, ctx: IncomingDamageContext) -> R:
        """Halves the damage of the hit just taken."""
        if ctx.attacker is None or ctx.attacker is not self.hit_by:
            return R.SKIPPED
        ctx.halve("Uncanny Dodge halves the attack's damage")
        return R.APPLIED

    @hook("on_incoming_damage", order=1)
    def forget(self, ctx: IncomingDamageContext) -> R:
        """Clears `hit_by` once the damage it was set for has arrived."""
        self.hit_by = None
        return R.SKIPPED
