"""Dual Wielder, a General feat (XPHB 203)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.features.feats.dual_wielding import DualWieldingAttack
from dndsim.hooks.contexts import AttackResolvedContext
from dndsim.hooks.decorator import R, hook

__all__ = ["DualWielder", "DualWieldingAttack"]


class DualWielder(Feature):
    """Offers `DualWieldingAttack`, and a second weapon drawn or stowed with
    each attack. The Builder applies the Ability Score Increase."""

    __slots__ = ()

    ID = "feat.dual_wielder"
    COMMANDS: ClassVar[tuple[str, ...]] = (DualWieldingAttack.ID,)
    SOURCE_REF = (
        "XPHB 203",
        "Ability Score Increase. Increase your Strength or Dexterity score by 1, to "
        "a maximum of 20. Enhanced Dual Wielding. When you take the Attack action "
        "on your turn and attack with a weapon that has the Light property, you can "
        "make one extra attack as a Bonus Action later on the same turn with a "
        "different weapon, which must be a Melee weapon that lacks the Two-Handed "
        "property. You don't add your ability modifier to the extra attack's damage "
        "unless that modifier is negative. Quick Draw. You can draw or stow two "
        "weapons that lack the Two-Handed property when you would normally be able "
        "to draw or stow only one.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "Quick Draw's second weapon is drawn or stowed only after the attack that "
        "allows it, may be a Two-Handed one, and comes with neither the turn's "
        "object interaction nor a Grapple or Shove: a swap says nothing of what it "
        "is for (SWAP)",
    )
    # No profile: it is an attack of its own, for a Bonus Action and without the
    # modifier, which `extra_attacks` does not say.
    EXPECTATION = "The extra attack takes a second weapon: a trial's owner has one"

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """One for each enemy and each weapon held or carried."""
        actor = self.creature
        if actor.economy.light_attack is None:
            return ()
        arms = dict.fromkeys((*actor.held, *actor.stowed))
        return [
            DualWieldingAttack(actor, enemy, weapon=weapon, log=world.log, world=world)
            for enemy in enemies_of(world, actor)
            for weapon in arms
        ]

    @hook("on_attack_resolved")
    def quick_draw(self, ctx: AttackResolvedContext) -> R:
        """Quick Draw, for the weapon an attack of the Attack action lets the
        owner equip or unequip."""
        if not ctx.attack.attack_action:
            return R.SKIPPED
        self.creature.economy.grant_swap()
        return R.APPLIED
