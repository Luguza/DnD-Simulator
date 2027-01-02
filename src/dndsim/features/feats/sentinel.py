"""Sentinel, a General feat (XPHB 207)."""

from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.feats.halted import Halted
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import (
    ActionContext,
    AttackResolvedContext,
    Combatant,
    Context,
    HitContext,
    MakeOpportunityAttack,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["Sentinel"]


class Sentinel(Feature):
    """An Opportunity Attack on an enemy within 5 feet that Disengages or hits
    somebody else, and a Speed of 0 for whomever one hits. The Builder applies the
    Ability Score Increase."""

    __slots__ = ()

    ID = "feat.sentinel"
    SOURCE_REF = (
        "XPHB 207",
        "Ability Score Increase. Increase your Strength or Dexterity score by 1, to a "
        "maximum of 20. Guardian. Immediately after a creature within 5 feet of you "
        "takes the Disengage action or hits a target other than you with an attack, "
        "you can make an Opportunity Attack against that creature. Halt. When you hit "
        "a creature with an Opportunity Attack, the creature's Speed becomes 0 for "
        "the rest of the current turn.",
    )
    # Halt's; Guardian has none: `extra_attacks` is of the owner's own turn, and no
    # key is an attack on another's.
    DEBUFF_PROFILE = Perturbation(
        speed=0, targets="target", duration=Duration.until_end_of_current_turn()
    )
    EXPECTATION = {
        # One Reaction a round, if either of the foe's two attacks on the ally, whose
        # AC is the foe's, hits; for one attack with the trial's longsword.
        "dealt": lambda at: (
            (1 - (1 - (21 - at.target_ac + at.foe_to_hit) / 20) ** 2)
            * (
                (21 - at.target_ac + at.strength + at.proficiency)
                / 20
                * (4.5 + at.strength)
                + 4.5 / 20
            )
        ),
    }

    @hook("on_observed_action")
    def disengaged(self, ctx: ActionContext) -> R:
        """Guardian, on a Disengage."""
        if ctx.kind is not ActionKind.DISENGAGE:
            return R.SKIPPED
        return self._guard(ctx, ctx.creature)

    @hook("on_observed_attack_resolved")
    def hit_another(self, ctx: AttackResolvedContext) -> R:
        """Guardian, on a hit."""
        if not ctx.outcome.is_hit or ctx.defender is self.owner:
            return R.SKIPPED
        return self._guard(ctx, ctx.attacker)

    def _guard(self, ctx: Context, foe: Combatant) -> R:
        # An Opportunity Attack is made against a creature one can see.
        me = self.creature
        if not me.is_enemy_of(foe) or me.distance_to(foe) > 5 or not me.can_see(foe):
            return R.SKIPPED
        if not me.economy.can_spend(ActionCost.REACTION):
            return R.SKIPPED
        ctx.follow_up(MakeOpportunityAttack(me, foe))
        return R.APPLIED

    @hook("on_hit")
    def halt(self, ctx: HitContext) -> R:
        """Halt."""
        if not ctx.attack.opportunity:
            return R.SKIPPED
        foe, until = ctx.defender, Duration.until_end_of_current_turn()
        ctx.apply_effect(foe, Halted(foe, duration=until, caster=self.owner))
        return R.APPLIED
