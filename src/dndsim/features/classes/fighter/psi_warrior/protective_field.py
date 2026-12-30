"""Protective Field (XPHB 98)."""

from itertools import product
from typing import Any

from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.fighter.psi_warrior.psionic_power import ENERGY
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import Amount, IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, ActionCost

__all__ = ["ProtectiveField"]


class ProtectiveField(Feature):
    """A Reaction and a Psionic Energy Die that take the die and the Intelligence
    modifier off damage to the owner or to a creature within 30 feet."""

    __slots__ = ("die",)

    ID = "fighter.psi_warrior.protective_field"
    CLASS = "Fighter"
    SUBCLASS = "Psi Warrior"
    LEVEL = 3
    PARAMS = (
        Param(
            "creatures",
            "whose damage to reduce, beside your own",
            selects=True,
            default="allies",
        ),
        Param("own", "whether to reduce your own damage", default="1"),
        Param("least", "the least damage worth a die", default="1"),
    )
    SOURCE_REF = (
        "XPHB 98",
        "When you or another creature you can see within 30 feet of you takes damage, "
        "you can take a Reaction to expend one Psionic Energy Die, roll the die, and "
        "reduce the damage taken by the number rolled plus your Intelligence modifier "
        "(minimum reduction of 1), as you create a momentary shield of telekinetic "
        "force. Psionic Power. The Psi Warrior Energy Dice table shows the die size "
        "and number of these dice you have when you reach certain Fighter levels. "
        "Some of your powers expend the Psionic Energy Die, as specified in a power's "
        "description, and you can't use a power if it requires you to use a die when "
        "all your Psionic Energy Dice are expended.",
    )
    # The owner or one ally. No key says that it costs a die, nor the minimum of 1,
    # which only a negative Intelligence modifier meets.
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Reduced(
            Amount(f.die, f.creature.modifier(Ability.INTELLIGENCE))
        ),
        targets="allies.within(30)",
        max_targets=1,
    )
    EXPECTATION = {"taken": lambda at: -_kept_off(at)}

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.die = self.table_dice("Die Size")

    @hook("on_incoming_damage", order=1, costs=ActionCost.REACTION, gate=ID)
    def shield_self(self, ctx: IncomingDamageContext) -> R:
        """The owner's own damage."""
        return self._reduce(ctx) if ctx.choices["own"] else R.SKIPPED

    @hook("on_observed_damage", order=1, costs=ActionCost.REACTION, gate=ID)
    def shield_another(self, ctx: IncomingDamageContext) -> R:
        """Another creature's, that the policy picked."""
        me, other = self.creature, ctx.defender
        if other not in ctx.choices["creatures"]:
            return R.SKIPPED
        if me.distance_to(other) > 30 or not me.can_see(other):
            return R.SKIPPED
        return self._reduce(ctx)

    def _reduce(self, ctx: IncomingDamageContext) -> R:
        """Expends the die, unless the defender is immune to the damage or takes
        too little."""
        immune = ctx.mitigation.immunities
        taken = sum(n for kind, n in ctx.amounts.items() if kind not in immune)
        resources = self.creature.resources
        if taken < max(ctx.choices["least"], 1) or not resources.can_spend(ENERGY):
            return R.SKIPPED
        resources.spend(ENERGY)
        rolled = ctx.roll_dice(self.die)
        intelligence = self.creature.modifier(Ability.INTELLIGENCE)
        ctx.reduce(flat=max(rolled + intelligence, 1))
        return R.APPLIED


def _kept_off(at: Any) -> float:
    """What one Reaction a round keeps off the first attack to hit, no more than
    the hit deals. The foe strikes the owner and the ally in turn, twice, and the
    dice last as many rounds as the pool has."""
    kept, still = 0.0, 1.0
    for ac in (at.own_ac, at.target_ac) * 2:
        hit = (21 - ac + at.foe_to_hit) / 20
        plain, critical = _off(at, at.foe_dice), _off(at, 2 * at.foe_dice)
        kept += still * ((hit - 1 / 20) * plain + critical / 20)
        still *= 1 - hit
    return kept


def _off(at: Any, dice: int) -> float:
    """Off a hit of `dice` d6s: the die is a d6, d8 from level 5, d10 from 11 and
    d12 from 17."""
    faces = 6 + 2 * ((at.level >= 5) + (at.level >= 11) + (at.level >= 17))
    dealt = [sum(each) + at.foe_flat for each in product(range(1, 7), repeat=dice)]
    kept = [
        min(damage, max(face + at.intelligence, 1))
        for damage in dealt
        for face in range(1, faces + 1)
    ]
    return float(sum(kept) / len(kept))
