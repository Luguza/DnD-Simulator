"""Fleet Step (XPHB 107)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.step_of_the_wind import FocusedStep, StepDash
from dndsim.hooks.contexts import (
    ActionContext,
    AttackDeclaredContext,
    MoveContext,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["FleetDash", "FleetFocus", "FleetStep"]


class FleetDash(StepDash):
    """`StepDash` for no Bonus Action."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.open_hand.fleet_step"
    COST: ClassVar[ActionCost | None] = None

    def _perform(self, rng: Rng) -> None:
        self.fold(StepDash(self.actor), rng=rng)


class FleetFocus(FocusedStep):
    """`FocusedStep` for no Bonus Action, its Focus Point expended."""

    __slots__ = ()

    ID: ClassVar[str] = "monk.open_hand.fleet_step_focus"
    COST: ClassVar[ActionCost | None] = None

    def _perform(self, rng: Rng) -> None:
        step = FocusedStep(self.actor)
        step.choices = self.choices
        self.fold(step, rng=rng)


class FleetStep(Feature):
    """Offers both from the end of a Bonus Action that was neither until its owner
    attacks, takes an action, of which each is one, walks, or ends the turn."""

    __slots__ = ("attacks",)

    ID = FleetDash.ID
    CLASS = "Monk"
    SUBCLASS = "Open Hand"
    LEVEL = 11
    COMMANDS: ClassVar[tuple[str, ...]] = (FleetDash.ID, FleetFocus.ID)
    SOURCE_REF = (
        "XPHB 107, 101",
        "When you take a Bonus Action other than Step of the Wind, you can also use "
        "Step of the Wind immediately after that Bonus Action. Step of the Wind. You "
        "can take the Dash action as a Bonus Action. Alternatively, you can expend 1 "
        "Focus Point to take both the Disengage and Dash actions as a Bonus Action, "
        "and your jump distance is doubled for the turn.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nobody jumps on the field: the doubled jump distance (SPEED)",
    )
    # No profile: no key is a Dash.
    EXPECTATION = "Movement and Opportunity Attacks: nobody moves in a trial"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # Those the Attack action had left as the Bonus Action ended.
        self.attacks: int | None = None

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """Both, while they are offered."""
        me = self.creature
        if self.attacks != me.economy.attacks:
            return ()
        return (FleetDash(me), FleetFocus(me))

    @hook("on_action_taken")
    def open(self, ctx: ActionContext) -> R:
        """Offers them after another Bonus Action of the owner's turn."""
        steps = (StepDash.ID, FocusedStep.ID)
        if ctx.cost is not ActionCost.BONUS_ACTION or ctx.action in steps:
            return R.SKIPPED
        self.attacks = self.creature.economy.attacks
        return R.APPLIED

    @hook("on_action")
    def act(self, ctx: ActionContext) -> R:
        """Any action is what came immediately after."""
        return self._close()

    @hook("on_declare_attack")
    def attack(self, ctx: AttackDeclaredContext) -> R:
        """So is an attack, one that is no action included."""
        return self._close()

    @hook("on_move")
    def move(self, ctx: MoveContext) -> R:
        """So is a walk."""
        return self._close()

    @hook("on_turn_end")
    def end(self, ctx: TurnContext) -> R:
        """Nothing comes after the turn."""
        return self._close()

    def _close(self) -> R:
        if self.attacks is None:
            return R.SKIPPED
        self.attacks = None
        return R.APPLIED
