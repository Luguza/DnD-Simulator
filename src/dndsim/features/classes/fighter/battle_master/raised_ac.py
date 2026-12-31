"""`RaisedAC`, what a Superiority Die added to an Armor Class leaves (XPHB 94, 95)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, Stacking
from dndsim.hooks.contexts import AttackDeclaredContext, Combatant
from dndsim.hooks.decorator import R, hook

__all__ = ["RaisedAC"]


class RaisedAC(Effect):
    """Adds `rolled` to the AC of its owner until the start of `caster`'s next
    turn. Those of two maneuvers add up."""

    __slots__ = ("rolled",)

    ID = "maneuver.raised_ac"
    STACKING: ClassVar[Stacking] = Stacking.STACK
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 94, 95",
        "Bait and Switch. Until the start of your next turn, you or the other creature "
        "(your choice) gains a bonus to AC equal to the number rolled. Evasive "
        "Footwork. You also roll the die and add the number rolled to your AC until "
        "the start of your next turn.",
    )

    def __init__(self, owner: Combatant, *, caster: Creature, rolled: int) -> None:
        until = Duration.until_start_of_next_turn_of(caster.initiative)
        super().__init__(owner, duration=until, caster=caster)
        self.rolled = rolled

    @hook("on_incoming_attack_declared")
    def harder_to_hit(self, ctx: AttackDeclaredContext) -> R:
        """Adds the number rolled."""
        ctx.ac_bonus.add(flat=self.rolled)
        return R.APPLIED
