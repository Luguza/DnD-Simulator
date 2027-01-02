"""Speedy, a General feat (XPHB 208). `dashing.py` is the Speed and what a Dash
gives."""

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.dashing import Dashing, Hastened
from dndsim.hooks.contexts import ActionContext, AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionKind

__all__ = ["Speedy"]


class Speedy(Feature):
    """10 feet more Speed, Difficult Terrain at no extra cost after a Dash, and
    Disadvantage on Opportunity Attacks against the owner. The Builder applies the
    Ability Score Increase."""

    __slots__ = ()

    ID = "feat.speedy"
    SOURCE_REF = (
        "XPHB 208",
        "Ability Score Increase. Increase your Dexterity or Constitution score by 1, "
        "to a maximum of 20. Speed Increase. Your Speed increases by 10 feet. Dash "
        "over Difficult Terrain. When you take the Dash action on your turn, Difficult "
        "Terrain doesn't cost you extra movement for the rest of that turn. Agile "
        "Movement. Opportunity Attacks have Disadvantage against you.",
    )
    # No profile: `speed` is the feet a creature is left with, and no key adds 10 to
    # whatever it has; and `their_disadvantage` is on every attack.
    EXPECTATION = "Speed and Opportunity Attacks: nobody moves in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        owner.effects.apply(Hastened(owner))

    @hook("on_action_taken")
    def dash(self, ctx: ActionContext) -> R:
        """Dash over Difficult Terrain."""
        if ctx.kind is not ActionKind.DASH or not self.creature.on_own_turn:
            return R.SKIPPED
        until = Duration.until_end_of_current_turn()
        ctx.apply_effect(self.owner, Dashing(self.owner, duration=until))
        return R.APPLIED

    @hook("on_incoming_attack_declared")
    def agile_movement(self, ctx: AttackDeclaredContext) -> R:
        """Agile Movement."""
        if not ctx.opportunity:
            return R.SKIPPED
        ctx.impose_disadvantage(self.ID)
        return R.APPLIED
