"""Defensive Duelist, a General feat (XPHB 203). `parrying.py` is what its Reaction
leaves."""

from typing import Any

from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.feats.parrying import Parrying
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import NATURAL_TWENTY
from dndsim.rules.enums import ActionCost, WeaponProperty

__all__ = ["DefensiveDuelist"]


class DefensiveDuelist(Feature):
    """A Reaction that raises the owner's AC against a melee hit and those to come."""

    __slots__ = ()

    ID = "feat.defensive_duelist"
    PARAMS = (
        Param(
            "regardless",
            "whether to take it against a hit it does not turn too, for the bonus "
            "against the attacks to come",
            default="False",
        ),
    )
    SOURCE_REF = (
        "XPHB 203",
        "Parry. If you're holding a Finesse weapon and another creature hits you with "
        "a melee attack, you can take a Reaction to add your Proficiency Bonus to "
        "your Armor Class, potentially causing the attack to miss you. You gain this "
        "bonus to your AC against melee attacks until the start of your next turn.",
    )
    # Against melee attacks alone, which no key says.
    BUFF_PROFILE = Perturbation(
        target_ac=lambda f: f.creature.proficiency_bonus,
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # Each of the foe's two attacks a round meets the bonus: the first hit it
        # turns is turned, and the attack after that one misses by as much. None of
        # the hits it turns is a Critical Hit.
        "foe_hit": lambda at: _hit(at) - at.proficiency / 20,
        "taken": lambda at: (
            -2 * at.proficiency / 20 * (3.5 * at.foe_dice + at.foe_flat)
        ),
    }

    @hook("on_hit_taken", costs=ActionCost.REACTION, gate=ID)
    def parry(self, ctx: HitContext) -> R:
        """Takes the bonus off the roll, and leaves it on the owner."""
        me = self.creature
        armed = any(weapon.has(WeaponProperty.FINESSE) for weapon in me.held)
        if not armed or ctx.attack.ranged or ctx.attacker is self.owner:
            return R.SKIPPED
        if not (self._turns(ctx) or ctx.choices["regardless"]):
            return R.SKIPPED
        bonus = me.proficiency_bonus
        ctx.roll.subtract(flat=bonus)
        until = Duration.until_start_of_next_turn_of(me.initiative)
        ctx.apply_effect(me, Parrying(me, duration=until, bonus=bonus))
        return R.APPLIED

    def _turns(self, ctx: HitContext) -> bool:
        """Whether the bonus makes the attack miss."""
        me, roll = self.creature, ctx.roll
        ac = me.armour_class + ctx.attack.ac_bonus.flat_total
        # A hit by a lower total was declared one, whatever the AC.
        beats = ac <= roll.total < ac + me.proficiency_bonus
        return beats and roll.natural != NATURAL_TWENTY


def _hit(at: Any) -> float:
    return float(21 - at.own_ac + at.foe_to_hit) / 20
