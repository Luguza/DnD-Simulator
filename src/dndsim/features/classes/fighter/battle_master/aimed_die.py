"""`AimedDie`, a Superiority Die expended before the attack it is added to
(XPHB 95)."""

from typing import ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect, Stacking
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    mark_maneuver,
    superiority_die,
)
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    AttackResolvedContext,
    Combatant,
    HitContext,
)
from dndsim.hooks.decorator import R, hook

__all__ = ["AimedDie"]


class AimedDie(Effect):
    """The die on its owner's next attack against `target` this turn, if it hits;
    ends with that attack. One `feinted` has Advantage too."""

    __slots__ = ("claimed", "creature", "feinted", "target")

    ID = "maneuver.aimed_die"
    # Refreshed, the first would keep its own target.
    STACKING: ClassVar[Stacking] = Stacking.STACK
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 95",
        "Feinting Attack. You have Advantage on your next attack roll against that "
        "target this turn. If that attack hits, add the Superiority Die to the "
        "attack's damage roll. Riposte. If you hit, add the Superiority Die to the "
        "attack's damage.",
    )

    def __init__(
        self, owner: Creature, target: Combatant, *, feinted: bool = False
    ) -> None:
        super().__init__(owner, duration=Duration.until_end_of_current_turn())
        self.creature = owner
        self.target = target
        self.feinted = feinted
        self.claimed = False

    @hook("on_declare_attack")
    def advantage(self, ctx: AttackDeclaredContext) -> R:
        """Gives a feint's Advantage."""
        if not self.feinted or ctx.defender is not self.target:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_declare_attack")
    def claim(self, ctx: AttackDeclaredContext) -> R:
        """Makes it that attack's one maneuver. A riposte's die ends instead with an
        attack that is no riposte: that one was prevented."""
        another = ctx.attack_action or ctx.opportunity or ctx.light
        if not self.feinted and (another or ctx.defender is not self.target):
            self.creature.effects.remove(self)
            return R.APPLIED
        self.claimed = ctx.defender is self.target and mark_maneuver(self.creature)
        return R.APPLIED if self.claimed else R.SKIPPED

    @hook("on_hit")
    def add_die(self, ctx: HitContext) -> R:
        """Adds the die."""
        if not self.claimed:
            return R.SKIPPED
        ctx.damage.add(dice=superiority_die(self.creature))
        return R.APPLIED

    @hook("on_attack_resolved")
    def over(self, ctx: AttackResolvedContext) -> R:
        """Ends, hit or miss."""
        if ctx.defender is not self.target:
            return R.SKIPPED
        self.creature.effects.remove(self)
        return R.APPLIED
