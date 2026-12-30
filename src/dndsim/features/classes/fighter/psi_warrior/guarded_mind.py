"""Guarded Mind (XPHB 99)."""

from typing import Final

from dndsim.features.base import Feature
from dndsim.features.classes.fighter.psi_warrior.psionic_power import ENERGY
from dndsim.features.perturbation import Perturbation, Resistance
from dndsim.hooks.contexts import IncomingDamageContext, TurnContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition, DamageType

__all__ = ["GuardedMind"]

_CONDITIONS: Final = frozenset({Condition.CHARMED, Condition.FRIGHTENED})


class GuardedMind(Feature):
    """Resistance to Psychic damage, and a Psionic Energy Die to end Charmed and
    Frightened as the owner's turn starts."""

    __slots__ = ()

    ID = "fighter.psi_warrior.guarded_mind"
    CLASS = "Fighter"
    SUBCLASS = "Psi Warrior"
    LEVEL = 10
    SOURCE_REF = (
        "XPHB 99, 98",
        "You have Resistance to Psychic damage. Moreover, if you start your turn with "
        "the Charmed or Frightened condition, you can expend a Psionic Energy Die (no "
        "action required) and end every effect on yourself giving you those "
        "conditions. Psionic Power. Some of your powers expend the Psionic Energy Die, "
        "as specified in a power's description, and you can't use a power if it "
        "requires you to use a die when all your Psionic Energy Dice are expended.",
    )
    # No key is a condition ended.
    BUFF_PROFILE = Perturbation(
        damage_taken=Resistance(frozenset({DamageType.PSYCHIC}))
    )
    EXPECTATION = {
        # The foe's Psychic attack halved: of d6s, rounding down keeps off 1/4 more.
        "taken": lambda at: (
            -(
                (21 - at.own_ac + at.foe_to_hit)
                / 20
                * ((3.5 * at.foe_dice + at.foe_flat) / 2 + 1 / 4)
                + 3.5 * at.foe_dice / 2 / 20
            )
        ),
    }

    @hook("on_incoming_damage")
    def resistance(self, ctx: IncomingDamageContext) -> R:
        """Resistance to Psychic damage."""
        if DamageType.PSYCHIC not in ctx.amounts:
            return R.SKIPPED
        ctx.add_resistance(DamageType.PSYCHIC)
        return R.APPLIED

    @hook("on_turn_start", gate=ID)
    def clear(self, ctx: TurnContext) -> R:
        """Expends the die and ends the effects."""
        effects, resources = self.creature.effects, self.creature.resources
        giving = [e for e in effects.active if not _CONDITIONS.isdisjoint(e.CONDITIONS)]
        if not giving or not resources.can_spend(ENERGY):
            return R.SKIPPED
        resources.spend(ENERGY)
        for effect in giving:
            effects.remove(effect)
        return R.APPLIED
