"""Protection, a Fighting Style feat (XPHB 209)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect, Stacking
from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["Protected", "Protection"]


class Protected(Effect):
    """Disadvantage on attack rolls against its owner while `caster` is within 5
    feet of it."""

    __slots__ = ()

    ID = "feat.protected"
    STACKING: ClassVar[Stacking] = Stacking.UNIQUE_PER_SOURCE
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 209",
        "You impose Disadvantage on the triggering attack roll and all other attack "
        "rolls against the target until the start of your next turn if you remain "
        "within 5 feet of the target.",
    )

    @hook("on_incoming_attack_declared")
    def interposed(self, ctx: AttackDeclaredContext) -> R:
        """Imposes it, on whoever attacks."""
        if self.caster is None or self.caster.distance_to(self.owner) > 5:
            return R.SKIPPED
        ctx.impose_disadvantage(self.name)
        return R.APPLIED


class Protection(Feature):
    """A Reaction that shields an ally within 5 feet, when the owner's policy
    says so."""

    __slots__ = ()

    ID = "feat.protection"
    SOURCE_REF = (
        "XPHB 209",
        "When a creature you can see attacks a target other than you that is within "
        "5 feet of you, you can take a Reaction to interpose your Shield if you're "
        "holding one. You impose Disadvantage on the triggering attack roll and all "
        "other attack rolls against the target until the start of your next turn if "
        "you remain within 5 feet of the target.",
    )
    # An ally, never the owner, and only while the owner stays beside it.
    BUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="allies.within(5)",
        max_targets=1,
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # Both attacks a round on the ally: a hit in h of them becomes one in
        # h * h, and a Critical Hit in 1/20 one in 1/400.
        "taken": lambda at: (
            -2
            * (
                _hit(at) * (1 - _hit(at)) * (3.5 * at.foe_dice + at.foe_flat)
                + 19 / 400 * 3.5 * at.foe_dice
            )
        ),
    }

    @hook("on_observed_attack_declared", costs=ActionCost.REACTION, gate=ID)
    def interpose(self, ctx: AttackDeclaredContext) -> R:
        """Spoils this attack roll, and leaves `Protected` on the target."""
        guard, target = self.creature, ctx.defender
        if not guard.shield or not guard.can_see(ctx.attacker):
            return R.SKIPPED
        if not guard.is_ally_of(target) or guard.distance_to(target) > 5:
            return R.SKIPPED
        ctx.impose_disadvantage(self.ID)
        until = Duration.until_start_of_next_turn_of(guard.initiative)
        ctx.apply_effect(target, Protected(target, duration=until, caster=guard))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.foe_to_hit) / 20
