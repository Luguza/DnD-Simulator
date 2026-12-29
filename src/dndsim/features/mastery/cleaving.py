"""What marks Cleave's extra attack (XPHB 214)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import Weapon
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    AttackResolvedContext,
    Combatant,
    HitContext,
)
from dndsim.hooks.decorator import R, hook

__all__ = ["Cleaving"]


class Cleaving(Effect):
    """Takes the ability modifier off its owner's next attack, if that is the
    extra one against `target`; ends with that attack, or as any other is
    declared."""

    __slots__ = ("creature", "declared", "target", "weapon")

    ID = "mastery.cleaving"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 214",
        "On a hit, the second creature takes the weapon's damage, but don't add "
        "your ability modifier to that damage unless that modifier is negative.",
    )

    def __init__(self, owner: Creature, target: Combatant, weapon: Weapon) -> None:
        until = Duration.until_end_of_current_turn()
        super().__init__(owner, duration=until, charges=1)
        self.creature = owner
        self.declared = False
        self.target = target
        self.weapon = weapon

    @hook("on_declare_attack")
    def declare(self, ctx: AttackDeclaredContext) -> R:
        """Knows the extra attack, or ends: that one was prevented."""
        if (
            self.declared
            or ctx.defender is not self.target
            or ctx.weapon != self.weapon
            or ctx.attack_action
            or ctx.opportunity
            or ctx.light
        ):
            self.consume()
        self.declared = True
        return R.APPLIED

    @hook("on_hit")
    def leave_out(self, ctx: HitContext) -> R:
        """Takes the modifier out of the weapon's damage unless negative."""
        part = ctx.damage.weapon
        modifier = self.creature.modifier(ctx.attack.ability)
        if part is None or modifier <= 0:
            return R.SKIPPED
        ctx.damage.replace(part, dice=part.dice, flat=part.flat - modifier)
        return R.APPLIED

    @hook("on_attack_resolved")
    def over(self, ctx: AttackResolvedContext) -> R:
        """Ends, hit or miss."""
        self.consume()
        return R.APPLIED
