"""What the Protection feat leaves on the creature it shields (XPHB 209)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, Stacking
from dndsim.hooks.contexts import AttackDeclaredContext, Combatant, EnterRadiusContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Protected"]


class Protected(Effect):
    """Disadvantage on attack rolls against its owner until `caster` is once
    more than 5 feet from it."""

    __slots__ = ("lapsed",)

    ID = "feat.protected"
    # Each its own, so that a new one is not a renewed one that has lapsed.
    STACKING: ClassVar[Stacking] = Stacking.STACK
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 209",
        "You impose Disadvantage on the triggering attack roll and all other attack "
        "rolls against the target until the start of your next turn if you remain "
        "within 5 feet of the target.",
    )

    def __init__(
        self, owner: Combatant, *, duration: Duration, guard: Creature
    ) -> None:
        super().__init__(owner, duration=duration, caster=guard)
        self.lapsed = False

    @property
    def radius_ft(self) -> int:
        """How far `caster` may be."""
        return 5

    @hook("on_incoming_attack_declared")
    def interposed(self, ctx: AttackDeclaredContext) -> R:
        """Imposes it, on whoever attacks."""
        guard = self.caster
        if self.lapsed or guard is None or guard.distance_to(self.owner) > 5:
            return R.SKIPPED
        ctx.impose_disadvantage(self.name)
        return R.APPLIED

    @hook("on_enter_radius")
    def caster_back(self, ctx: EnterRadiusContext) -> R:
        """Lapses: a `caster` that comes near did not remain."""
        if ctx.mover is not self.caster:
            return R.SKIPPED
        self.lapsed = True
        return R.APPLIED
