"""Retaliation (XPHB 54)."""

from typing import Any

from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import Feature
from dndsim.hooks.contexts import DamageTakenContext, MakeAttack
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["Retaliation"]


class Retaliation(Feature):
    """A Reaction attack on an enemy within 5 feet that damaged the owner, with
    the first melee weapon it holds, or else an Unarmed Strike."""

    __slots__ = ()

    ID = "barbarian.berserker.retaliation"
    CLASS = "Barbarian"
    SUBCLASS = "Berserker"
    LEVEL = 10
    SOURCE_REF = (
        "XPHB 54",
        "When you take damage from a creature that is within 5 feet of you, you can "
        "take a Reaction to make one melee attack against that creature, using a "
        "weapon or an Unarmed Strike.",
    )
    # No profile: `extra_attacks` is of the owner's own turn, and no key is an
    # attack on another's.
    EXPECTATION = {
        # One Reaction a round, if either of the foe's two attacks on the owner
        # hits, for one attack with the trial's greatsword.
        "dealt": lambda at: (
            (1 - (1 - (21 - at.own_ac + at.foe_to_hit) / 20) ** 2)
            * (_hit(at) * (7 + at.strength) + 7 / 20)
        ),
    }

    @hook("on_damage_taken", costs=ActionCost.REACTION, gate=ID)
    def retaliate(self, ctx: DamageTakenContext) -> R:
        """Asks for the attack."""
        me, attacker = self.creature, ctx.attacker
        if attacker is None or not me.is_enemy_of(attacker):
            return R.SKIPPED
        if me.distance_to(attacker) > 5:
            return R.SKIPPED
        weapon = next((held for held in me.held if not held.ranged), UNARMED_STRIKE)
        ctx.follow_up(MakeAttack(me, attacker, weapon))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
