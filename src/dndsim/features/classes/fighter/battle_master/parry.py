"""Parry, a Battle Master maneuver (XPHB 95)."""

from itertools import product
from typing import Any

from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    has_die,
    spend_die,
    superiority_die,
)
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount, IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, ActionCost

__all__ = ["Parry"]


class Parry(Feature):
    """A Reaction and a die that take the die and the better of two modifiers off
    a melee attack's damage."""

    __slots__ = ()

    ID = "maneuver.parry"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    PARAMS = (Param("least", "the least damage worth a die", default="1"),)
    SOURCE_REF = (
        "XPHB 95",
        "When another creature damages you with a melee attack roll, you can take a "
        "Reaction and expend one Superiority Die to reduce the damage by the number "
        "you roll on your Superiority Die plus your Strength or Dexterity modifier "
        "(your choice).",
    )
    # Of a melee attack alone, and for a die, which no key says.
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Reduced(Amount(superiority_die(f.creature), f.modifier)),
    )
    EXPECTATION = {"taken": lambda at: -_kept_off(at)}

    @property
    def modifier(self) -> int:
        """The better of the two."""
        me = self.creature
        return max(me.modifier(Ability.STRENGTH), me.modifier(Ability.DEXTERITY))

    # After a feature that makes the owner immune.
    @hook("on_incoming_damage", order=1, costs=ActionCost.REACTION, gate=ID)
    def parry(self, ctx: IncomingDamageContext) -> R:
        """Reduces the damage, if there is any. What an attack deals on a miss it
        deals "with a melee attack roll" too."""
        attack, immune = ctx.attack, ctx.mitigation.immunities
        if attack is None or attack.ranged or ctx.attacker is self.owner:
            return R.SKIPPED
        taken = sum(n for kind, n in ctx.amounts.items() if kind not in immune)
        if taken < max(ctx.choices["least"], 1) or not has_die(self.creature):
            return R.SKIPPED
        off = ctx.roll_dice(spend_die(self.creature)) + self.modifier
        # A modifier of -1 can leave nothing to take off.
        if off > 0:
            ctx.reduce(flat=off)
        return R.APPLIED


def _kept_off(at: Any) -> float:
    """What one Reaction a round keeps off the first of the foe's two attacks on
    the owner to hit, no more than the hit deals."""
    hit = (21 - at.own_ac + at.foe_to_hit) / 20
    plain, critical = _off(at, at.foe_dice), _off(at, 2 * at.foe_dice)
    first = plain + 1 / 20 / hit * (critical - plain)
    return float((1 - (1 - hit) ** 2) * first)


def _off(at: Any, dice: int) -> float:
    """Off a hit of `dice` d6s: the die is a d8."""
    better = max(at.strength, at.dexterity)
    dealt = [sum(faces) + at.foe_flat for faces in product(range(1, 7), repeat=dice)]
    kept = [min(damage, face + better) for damage in dealt for face in range(1, 9)]
    return float(sum(kept) / len(kept))
