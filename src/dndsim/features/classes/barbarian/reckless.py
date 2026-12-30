"""`Reckless`, what Reckless Attack leaves on the Barbarian (XPHB 52)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["Reckless"]


class Reckless(Effect):
    """Advantage on its owner's Strength attack rolls, and on every attack roll
    against it. `rage` is the Rage that was active as it was used, or `None`."""

    __slots__ = ("rage",)

    ID = "barbarian.reckless"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 52",
        "Doing so gives you Advantage on attack rolls using Strength until the start "
        "of your next turn, but attack rolls against you have Advantage during that "
        "time.",
    )

    def __init__(self, owner: Creature, *, duration: Duration) -> None:
        super().__init__(owner, duration=duration)
        self.rage = active_rage(owner)

    @classmethod
    def of(cls, creature: Creature) -> "Reckless | None":
        """The one on `creature`, or `None`."""
        return next((e for e in creature.effects if type(e) is cls), None)

    @classmethod
    def used_by(cls, attacker: Creature, ctx: AttackDeclaredContext) -> bool:
        """Whether Reckless Attack is in use for this attack of `attacker`'s,
        which may be the one it was used on."""
        queued = (effect for _, effect in ctx.pending_effects)
        return any(type(effect) is cls for effect in (*attacker.effects, *queued))

    @hook("on_declare_attack")
    def attacks(self, ctx: AttackDeclaredContext) -> R:
        """Advantage on "attack rolls using Strength"."""
        if ctx.ability is not Ability.STRENGTH:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_incoming_attack_declared")
    def attacked(self, ctx: AttackDeclaredContext) -> R:
        """ "attack rolls against you have Advantage"."""
        ctx.grant_advantage(self.name)
        return R.APPLIED
