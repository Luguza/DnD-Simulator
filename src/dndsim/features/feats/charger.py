"""Charger, a General feat (XPHB 202)."""

from typing import ClassVar

from dndsim.actions.unarmed import Grapple, ShoveDown, ShovePush
from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.run_up import RunUp
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    ActionContext,
    AttackResolvedContext,
    ForcedSaveContext,
    HitContext,
    MoveContext,
    Push,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import CELL_SIZE_FT, SIZE_ORDER
from dndsim.rules.enums import ActionKind

__all__ = ["Charger"]


class Charger(Feature):
    """A longer Dash, and 1d8 or a push on a hit after a straight run. The
    Builder applies the Ability Score Increase."""

    __slots__ = ("run_up",)

    ID = "feat.charger"
    PARAMS = (Param("push", "feet to push, up to 10; under 5 is the 1d8", default="0"),)
    SOURCE_REF = (
        "XPHB 202",
        "Ability Score Increase. Increase your Strength or Dexterity score by 1, to "
        "a maximum of 20. Improved Dash. When you take the Dash action, your Speed "
        "increases by 10 feet for that action. Charge Attack. If you move at least "
        "10 feet in a straight line toward a target immediately before hitting it "
        "with a melee attack roll as part of the Attack action, choose one of the "
        "following effects: gain a 1d8 bonus to the attack's damage roll, or push "
        "the target up to 10 feet away if it is no more than one size larger than "
        "you. You can use this benefit only once on each of your turns.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the last two squares of the run are a straight line if each came 5 feet "
        "nearer to the target, though the second may turn by 45 degrees: a walk is "
        "squares, and only eight directions are straight on them (STRAIGHT)",
    )
    # No profile: a rider on one hit, and no key says where a creature stands.
    EXPECTATION = "The run before the hit: nobody walks in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.run_up = RunUp(owner)

    @hook("on_action_taken")
    def improved_dash(self, ctx: ActionContext) -> R:
        """Improved Dash."""
        if ctx.kind is not ActionKind.DASH:
            return R.SKIPPED
        self.creature.economy.grant_movement(10)
        return R.APPLIED

    @hook("on_turn_start")
    def stands(self, ctx: TurnContext) -> R:
        """Starts the run over."""
        self.run_up.restart()
        return R.APPLIED

    @hook("on_move")
    def runs(self, ctx: MoveContext) -> R:
        """Adds to the run."""
        self.run_up.extend(ctx)
        return R.APPLIED

    @hook("on_action")
    def acts(self, ctx: ActionContext) -> R:
        """Starts the run over, but not for the Attack action, which the hit is
        part of."""
        if ctx.kind is ActionKind.ATTACK:
            return R.SKIPPED
        self.run_up.restart()
        return R.APPLIED

    @hook("on_forced_save")
    def grapples_or_shoves(self, ctx: ForcedSaveContext) -> R:
        """Starts the run over: it is an attack of the action, and resolves
        none."""
        if ctx.against.effect not in (Grapple.ID, ShoveDown.ID, ShovePush.ID):
            return R.SKIPPED
        self.run_up.restart()
        return R.APPLIED

    @hook("on_attack_resolved")
    def attacked(self, ctx: AttackResolvedContext) -> R:
        """Starts the run over: the next attack is not immediately after it."""
        self.run_up.restart()
        return R.APPLIED

    @hook("on_hit", once_per=Reset.OWN_TURN, gate=ID)
    def charge(self, ctx: HitContext) -> R:
        """Charge Attack."""
        target = ctx.defender
        if not self.run_up.ended_in(ctx):
            return R.SKIPPED
        feet = min(int(ctx.choices["push"]), 10)
        if feet < CELL_SIZE_FT:
            ctx.damage.add(dice="1d8")
            return R.APPLIED
        if SIZE_ORDER[target.size] > SIZE_ORDER[self.owner.size] + 1:
            return R.SKIPPED
        ctx.follow_up(Push(target, self.owner, feet))
        return R.APPLIED
