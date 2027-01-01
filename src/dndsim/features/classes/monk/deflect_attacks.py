"""Deflect Attacks (XPHB 102)."""

from itertools import product
from typing import Any, Final

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.monk.focus import focus_dc, has_point, spend_point
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.hooks.contexts import (
    Against,
    Amount,
    Combatant,
    DealDamage,
    ForceSave,
    IncomingDamageContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, ActionCost, DamageType

__all__ = ["DeflectAttacks"]

_DEFLECTED: Final = frozenset(
    {DamageType.BLUDGEONING, DamageType.PIERCING, DamageType.SLASHING}
)


class DeflectAttacks(Feature):
    """A Reaction that takes 1d10, Dexterity and the level off a hit, and a Focus
    Point that turns one reduced to nothing on somebody else."""

    __slots__ = ("dice",)

    ID = "monk.deflect_attacks"
    CLASS = "Monk"
    LEVEL = 3
    PARAMS = (
        Param("redirect", "whether to expend a point to redirect", default="True"),
        Param(
            "target",
            "at whom: the first of these in range and in sight",
            selects=True,
            default="enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 102, 101",
        "When an attack roll hits you and its damage includes Bludgeoning, Piercing, "
        "or Slashing damage, you can take a Reaction to reduce the attack's total "
        "damage against you. The reduction equals 1d10 plus your Dexterity modifier "
        "and Monk level. If you reduce the damage to 0, you can expend 1 Focus Point "
        "to redirect some of the attack's force. If you do so, choose a creature you "
        "can see within 5 feet of yourself if the attack was a melee attack or a "
        "creature you can see within 60 feet of yourself that isn't behind Total Cover "
        "if the attack was a ranged attack. That creature must succeed on a Dexterity "
        "saving throw or take damage equal to two rolls of your Martial Arts die plus "
        "your Dexterity modifier. The damage is the same type dealt by the attack. "
        "Monk's Focus. Some features that use Focus Points require your target to make "
        "a saving throw. The save DC equals 8 plus your Wisdom modifier and "
        "Proficiency Bonus.",
    )
    # Off all of a hit that deals one of the three among others; once, for the
    # Reaction. No key is the damage redirected.
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Reduced(Amount("1d10", f.bonus), _DEFLECTED)
    )
    EXPECTATION = {
        # Of the foe's two attacks on the owner one is Slashing, and no other.
        "taken": lambda at: -_by_roll(at, lambda damage, off: min(damage, off)),
        "dealt": lambda at: (
            _by_roll(at, lambda damage, off: float(off >= damage))
            # What the foe's d20 and bonus have to stay under.
            * (7 + at.proficiency + at.wisdom - at.foe_saves["dexterity"])
            / 20
            # Twice 1d6, or 1d8 from level 5 and 1d10 from 11.
            * (7 + 2 * (at.level >= 5) + 2 * (at.level >= 11) + at.dexterity)
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.dice = self.table_dice("Martial Arts")

    @property
    def bonus(self) -> int:
        """What is added to the 1d10."""
        return self.creature.modifier(Ability.DEXTERITY) + self.creature.level

    # After a feature that makes the owner immune.
    @hook("on_incoming_damage", order=1, costs=ActionCost.REACTION, gate=ID)
    def deflect(self, ctx: IncomingDamageContext) -> R:
        """Reduces the damage, and redirects when none of it is left."""
        amounts, immune = ctx.amounts, ctx.mitigation.immunities
        kinds = [kind for kind in amounts if kind in _DEFLECTED and amounts[kind] > 0]
        taken = sum(n for kind, n in amounts.items() if kind not in immune)
        if not ctx.is_hit or not kinds or taken < 1:
            return R.SKIPPED
        off = ctx.roll_dice(Dice(1, 10)) + self.bonus
        ctx.reduce(flat=off)
        if off >= taken and ctx.choices["redirect"]:
            # Of several of the three types, the one there was most of.
            self._redirect(ctx, max(kinds, key=lambda kind: amounts[kind]))
        return R.APPLIED

    def _redirect(self, ctx: IncomingDamageContext, kind: DamageType) -> None:
        me, attack = self.creature, ctx.attack
        near = me.within(60 if attack is not None and attack.ranged else 5)
        seen = (one for one in ctx.choices["target"] if one in near and me.can_see(one))
        target = next(seen, None)
        if target is None or not has_point(me):
            return
        spend_point(me)
        amount = Amount(self.dice.doubled(), me.modifier(Ability.DEXTERITY))

        def struck(one: Combatant) -> tuple[DealDamage]:
            return (DealDamage(one, amount, kind, me),)

        save, dc, why = Ability.DEXTERITY, focus_dc(me), Against(self.ID)
        ctx.follow_up(ForceSave((target,), save, dc, me, why, struck, damaging=True))


def _by_roll(at: Any, worth: Any) -> float:
    """What a Slashing attack of the foe's on the owner comes to, `worth` being of the
    damage of a hit and what the Reaction takes off it."""
    hit = (21 - at.own_ac + at.foe_to_hit) / 20
    offs = [face + at.dexterity + at.level for face in range(1, 11)]

    def mean(dice: int) -> float:
        rolls = [sum(r) + at.foe_flat for r in product(range(1, 7), repeat=dice)]
        each = [worth(damage, off) for damage in rolls for off in offs]
        return float(sum(each) / len(each))

    plain, critical = mean(at.foe_dice), mean(2 * at.foe_dice)
    return float((hit - 1 / 20) * plain + critical / 20)
