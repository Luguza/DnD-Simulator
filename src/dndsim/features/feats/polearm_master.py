"""Polearm Master, a General feat (XPHB 206)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.feats.pole_strike import PoleStrike, held_polearm, is_polearm
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import (
    ActionContext,
    AttackResolvedContext,
    EnterRadiusContext,
    MakeAttack,
    MoveContext,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost, ActionKind

__all__ = ["PolearmMaster"]


class PolearmMaster(Feature):
    """A Bonus Action attack after an Attack action with a polearm, and a
    Reaction attack on an enemy that comes into its reach. The Builder
    applies the Ability Score Increase.

    The first is offered once the action's last attack is made, until its owner
    takes another action, walks, or ends the turn."""

    __slots__ = ("pole", "swung")

    ID = PoleStrike.ID
    REACTIVE: ClassVar[str] = "feat.polearm_master_reactive"
    SOURCE_REF = (
        "XPHB 206",
        "Ability Score Increase. Increase your Dexterity or Strength score by 1, to "
        "a maximum of 20. Pole Strike. Immediately after you take the Attack action "
        "and attack with a Quarterstaff, a Spear, or a weapon that has the Heavy and "
        "Reach properties, you can use a Bonus Action to make a melee attack with "
        "the opposite end of the weapon. The weapon deals Bludgeoning damage, and "
        "the weapon's damage die for this attack is a d4. Reactive Strike. While "
        "you're holding a Quarterstaff, a Spear, or a weapon that has the Heavy and "
        "Reach properties, you can take a Reaction to make one melee attack against "
        "a creature that enters the reach you have with that weapon.",
    )
    COMMANDS: ClassVar[tuple[str, ...]] = (PoleStrike.ID,)
    # For a d4 and a Bonus Action, which no key says; nor has one a word for an
    # attack on another's turn.
    BUFF_PROFILE = Perturbation(extra_attacks=1)
    EXPECTATION = {
        # 1d4 and the modifier, and another d4 on a Critical Hit; nobody walks into
        # reach in a trial.
        "dealt": lambda at: (
            (2.5 + at.strength)
            * (21 - at.target_ac + at.strength + at.proficiency)
            / 20
            + 2.5 / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # What the Attack action under way attacked with, and once it is over.
        self.swung: Weapon | None = None
        self.pole: Weapon | None = None

    @property
    def radius_ft(self) -> int:
        """The reach with the polearm held, or 0, which nobody enters."""
        held = held_polearm(self.creature)
        return 0 if held is None else self.creature.reach_with(held)

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """One Pole Strike for each enemy."""
        actor, weapon = self.creature, self.pole
        if weapon is None:
            return ()
        return [
            PoleStrike(actor, enemy, weapon=weapon, log=world.log, world=world)
            for enemy in enemies_of(world, actor)
        ]

    @hook("on_attack_resolved")
    def swing(self, ctx: AttackResolvedContext) -> R:
        """Remembers the polearm; a thrown one has left the hand."""
        weapon = ctx.weapon
        if not (ctx.attack.attack_action and isinstance(weapon, Weapon)):
            return R.SKIPPED
        if not is_polearm(weapon):
            return R.SKIPPED
        self.swung = None if ctx.attack.thrown else weapon
        return R.APPLIED

    @hook("on_action_taken")
    def act(self, ctx: ActionContext) -> R:
        """Makes Pole Strike possible after the Attack action, and no longer
        after any other."""
        if ctx.kind is not ActionKind.ATTACK or self.swung is None:
            return self._close()
        self.pole, self.swung = self.swung, None
        return R.APPLIED

    @hook("on_move")
    def move(self, ctx: MoveContext) -> R:
        """What came immediately after is a walk."""
        return self._close()

    @hook("on_turn_end")
    def end(self, ctx: TurnContext) -> R:
        """No Bonus Action is left to take."""
        return self._close()

    def _close(self) -> R:
        if self.pole is None:
            return R.SKIPPED
        self.pole = None
        return R.APPLIED

    @hook("on_enter_radius", costs=ActionCost.REACTION, gate=REACTIVE)
    def reactive_strike(self, ctx: EnterRadiusContext) -> R:
        """Reactive Strike."""
        held = held_polearm(self.creature)
        if held is None or not self.creature.is_enemy_of(ctx.mover):
            return R.SKIPPED
        ctx.follow_up(MakeAttack(self.owner, ctx.mover, held))
        return R.APPLIED
