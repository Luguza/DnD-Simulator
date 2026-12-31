"""Riposte, a Battle Master maneuver (XPHB 95)."""

from typing import Any

from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.aimed_die import AimedDie
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
)
from dndsim.hooks.contexts import AttackResolvedContext, GiveEffect, MakeAttack
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["Riposte"]


class Riposte(Feature):
    """A Reaction and a die for a melee attack on an enemy that missed the owner
    with one, with the first melee weapon it holds that reaches, or else an Unarmed
    Strike."""

    __slots__ = ()

    ID = "maneuver.riposte"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 95, 93",
        "When a creature misses you with a melee attack roll, you can take a Reaction "
        "and expend one Superiority Die to make a melee attack roll with a weapon or "
        "an Unarmed Strike against the creature. If you hit, add the Superiority Die "
        "to the attack's damage. Combat Superiority. You can use only one maneuver "
        "per attack.",
    )
    # No profile: `extra_attacks` is of the owner's own turn, and no key is an
    # attack on another's.
    EXPECTATION = {
        # One Reaction a round, if either of the foe's two attacks on the owner
        # misses, for one attack with the trial's greatsword and a d8.
        "dealt": lambda at: (
            (1 - ((21 - at.own_ac + at.foe_to_hit) / 20) ** 2)
            * (_hit(at) * (7 + at.strength + 4.5) + (7 + 4.5) / 20)
        ),
    }

    # Not `on_observed_miss`, where another may still make the miss a hit.
    @hook("on_observed_attack_resolved", costs=ActionCost.REACTION, gate=ID)
    def riposte(self, ctx: AttackResolvedContext) -> R:
        """Expends the die and asks for the attack."""
        me, foe = self.creature, ctx.attacker
        if ctx.defender is not self.owner or not me.is_enemy_of(foe):
            return R.SKIPPED
        if ctx.outcome.is_hit or ctx.attack.ranged or not has_die(me):
            return R.SKIPPED
        away = me.distance_to(foe)
        # Within its reach a Thrown weapon is swung.
        for weapon in (*me.held, UNARMED_STRIKE):
            if not weapon.ranged and away <= me.reach_with(weapon):
                spend_die(me)
                # In this order: the die is for the attack that follows it.
                ctx.follow_up(GiveEffect(me, AimedDie(me, foe)))
                ctx.follow_up(MakeAttack(me, foe, weapon))
                return R.APPLIED
        return R.SKIPPED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20
