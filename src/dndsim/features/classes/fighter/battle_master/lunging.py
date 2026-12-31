"""`Lunging`, what Lunging Attack leaves for the rest of the turn (XPHB 95)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    SUPERIORITY,
    mark_maneuver,
    superiority_die,
)
from dndsim.hooks.contexts import (
    ActionContext,
    AttackResolvedContext,
    ForcedSaveContext,
    HitContext,
    MoveContext,
    ResourceSpentContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionKind

__all__ = ["Lunging"]


class Lunging(Effect):
    """The die on one melee hit of the Attack action this turn that comes
    immediately after a walk. `moved` is whether a walk was the last thing its
    owner did: one square of it is a straight line."""

    __slots__ = ("creature", "moved")

    ID = "maneuver.lunging"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 95",
        "If you move at least 5 feet in a straight line immediately before hitting "
        "with a melee attack as part of the Attack action on this turn, you can add "
        "the Superiority Die to the attack's damage roll.",
    )

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner, duration=Duration.until_end_of_current_turn())
        self.creature = owner
        self.moved = False

    @hook("on_move")
    def moves(self, ctx: MoveContext) -> R:
        """Readies the die."""
        self.moved = True
        return R.APPLIED

    @hook("on_action")
    def acts(self, ctx: ActionContext) -> R:
        """Spoils the walk, but for the Attack action, which the hit is part of."""
        return R.SKIPPED if ctx.kind is ActionKind.ATTACK else self._spoil()

    @hook("on_forced_save")
    def grapples_or_shoves(self, ctx: ForcedSaveContext) -> R:
        """Spoils it: an attack of the action that resolves none."""
        return self._spoil()

    @hook("on_resource_spent")
    def directs(self, ctx: ResourceSpentContext) -> R:
        """Spoils it: Commander's Strike is another such attack, and is no action to
        be told of."""
        return self._spoil() if ctx.resource == SUPERIORITY else R.SKIPPED

    @hook("on_attack_resolved")
    def attacked(self, ctx: AttackResolvedContext) -> R:
        """Spoils it: the next hit is not immediately after."""
        return self._spoil()

    # Ahead of the maneuvers on a hit, so that none expends a second die.
    @hook("on_hit", order=-1)
    def lunge(self, ctx: HitContext) -> R:
        """Adds the die, once."""
        attack = ctx.attack
        if attack.ranged or not (attack.attack_action and self.moved):
            return R.SKIPPED
        if not mark_maneuver(self.creature):
            return R.SKIPPED
        ctx.damage.add(dice=superiority_die(self.creature))
        self.creature.effects.remove(self)
        return R.APPLIED

    def _spoil(self) -> R:
        if not self.moved:
            return R.SKIPPED
        self.moved = False
        return R.APPLIED
