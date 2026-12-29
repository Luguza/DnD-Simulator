"""Slow, a weapon mastery property (XPHB 214)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect
from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.hooks.contexts import AttackResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Mastery

__all__ = ["Slow", "Slowed"]


class Slowed(Effect):
    """10 feet less Speed. A creature holds one, whoever slowed it, until the
    last of its deadlines."""

    __slots__ = ()

    ID = "mastery.slowed"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 214",
        "you can reduce its Speed by 10 feet until the start of your next turn. If "
        "the creature is hit more than once by weapons that have this property, the "
        "Speed reduction doesn't exceed 10 feet.",
    )

    @property
    def speed_change_ft(self) -> int:
        return -10

    def refresh(self) -> None:
        """A second wielder's next turn may start before the first's."""
        held = self.expiry
        super().refresh()
        if held is not None and self.expiry is not None:
            self.expiry = max(held, self.expiry, key=lambda expiry: expiry.end)


class Slow(Feature):
    """Slows the creature hit and damaged."""

    __slots__ = ()

    ID = "mastery.slow"
    SOURCE_REF = (
        "XPHB 214",
        "If you hit a creature with this weapon and deal damage to it, you can "
        "reduce its Speed by 10 feet until the start of your next turn. If the "
        "creature is hit more than once by weapons that have this property, the "
        "Speed reduction doesn't exceed 10 feet.",
    )
    # No profile: `speed` is the feet a creature is left with, and no key takes
    # 10 off whatever it has.
    EXPECTATION = "Speed: nobody moves in a trial"

    @hook("on_attack_resolved")
    def slow(self, ctx: AttackResolvedContext) -> R:
        """Leaves `Slowed` on the target."""
        if not (ctx.outcome.is_hit and ctx.damage_dealt):
            return R.SKIPPED
        if not uses(self.creature, ctx.attack, Mastery.SLOW):
            return R.SKIPPED
        until = Duration.until_start_of_next_turn_of(self.owner.initiative)
        ctx.apply_effect(
            ctx.defender, Slowed(ctx.defender, duration=until, caster=self.owner)
        )
        return R.APPLIED
