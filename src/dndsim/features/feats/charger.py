"""Charger, a General feat (XPHB 202)."""

from typing import ClassVar

from dndsim.core.geometry import Cell, distance_ft
from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    ActionContext,
    AttackResolvedContext,
    Combatant,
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

    __slots__ = ("path",)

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
        # The squares stood on since the turn began or the owner last attacked.
        self.path: list[Cell] = []

    @hook("on_action_taken")
    def improved_dash(self, ctx: ActionContext) -> R:
        """Improved Dash."""
        if ctx.kind is not ActionKind.DASH:
            return R.SKIPPED
        self.creature.economy.grant_movement(10)
        return R.APPLIED

    @hook("on_turn_start")
    def stands(self, ctx: TurnContext) -> R:
        """Starts the path over."""
        self.path = [self.creature.position]
        return R.APPLIED

    @hook("on_move")
    def runs(self, ctx: MoveContext) -> R:
        """Adds to the path."""
        self.path += (Cell(square.x, square.y) for square in ctx.route)
        return R.APPLIED

    @hook("on_attack_resolved")
    def attacked(self, ctx: AttackResolvedContext) -> R:
        """Starts the path over: the next attack is not immediately after it."""
        self.path = [self.creature.position]
        return R.APPLIED

    def _charged(self, target: Combatant) -> bool:
        """Whether each of the last two squares moved brought the owner 5 feet
        nearer to `target`, which no two do that turn aside or back."""
        cells, stands = self.path[-3:], Cell(target.position.x, target.position.y)
        if len(cells) < 3 or cells[-1] != self.creature.position:
            return False
        size = self.owner.size
        far, near, there = (
            distance_ft(cell, stands, origin_size=size, destination_size=target.size)
            for cell in cells
        )
        return far - near == near - there == CELL_SIZE_FT

    @hook("on_hit", once_per=Reset.OWN_TURN, gate=ID)
    def charge(self, ctx: HitContext) -> R:
        """Charge Attack."""
        attack, target = ctx.attack, ctx.defender
        if attack.ranged or not (attack.attack_action and self.creature.on_own_turn):
            return R.SKIPPED
        if not self._charged(target):
            return R.SKIPPED
        feet = min(int(ctx.choices["push"]), 10)
        if feet < CELL_SIZE_FT:
            ctx.damage.add(dice="1d8")
            return R.APPLIED
        if SIZE_ORDER[target.size] > SIZE_ORDER[self.owner.size] + 1:
            return R.SKIPPED
        ctx.follow_up(Push(target, self.owner, feet))
        return R.APPLIED
