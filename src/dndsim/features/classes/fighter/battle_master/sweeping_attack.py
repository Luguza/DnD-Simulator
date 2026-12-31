"""Sweeping Attack, a Battle Master maneuver (XPHB 95)."""

from typing import ClassVar

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import within_reach
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    use_maneuver,
)
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    Amount,
    Combatant,
    DamageRolledContext,
    DealDamage,
    HitContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import NATURAL_TWENTY

__all__ = ["SweepingAttack"]


class SweepingAttack(Feature):
    """A Superiority Die of damage to a second creature on a melee hit. `swept` is
    whom the attack under way goes on to, and for what."""

    __slots__ = ("swept",)

    ID = "maneuver.sweeping_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    PARAMS = (
        Param(
            "second",
            "whom to damage: the first of these within 5 feet of the creature hit and "
            "within reach",
            selects=True,
            default="enemies",
        ),
    )
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with a melee attack roll using a weapon or an "
        "Unarmed Strike, you can expend one Superiority Die to attempt to damage "
        "another creature. Choose another creature within 5 feet of the original "
        "target and within your reach. If the original attack roll would hit the "
        "second creature, it takes damage equal to the number you roll on your "
        "Superiority Die. The damage is of the same type dealt by the original "
        "attack. Combat Superiority. You can use only one maneuver per attack. You "
        "have four Superiority Dice, which are d8.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the second creature's Armor Class is without what is added only as it is "
        "attacked, such as another maneuver's die: nobody attacks it (DECLARED-AC)",
    )
    # No profile: damage after one hit, to another creature.
    EXPECTATION = "The die is a second enemy's to take: a trial has one foe"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.swept: tuple[Combatant, Dice] | None = None

    @hook("on_hit", gate=ID)
    def sweep(self, ctx: HitContext) -> R:
        """Expends the die on the second creature chosen, which the roll may miss."""
        me, weapon, roll = self.creature, ctx.weapon, ctx.roll
        self.swept = None
        if ctx.attack.ranged or not isinstance(weapon, Weapon):
            return R.SKIPPED
        beside = ctx.defender.within(5)
        near = (one for one in ctx.choices["second"] if one in beside)
        second = next((one for one in near if within_reach(me, one, weapon)), None)
        die = None if second is None else use_maneuver(me)
        if second is None or die is None:
            return R.SKIPPED
        if roll.natural == NATURAL_TWENTY or roll.total >= second.armour_class:
            self.swept = second, die
        return R.APPLIED

    # What type the attack deals is settled only here. The weapon's is the first.
    @hook("on_damage_rolled")
    def follow_through(self, ctx: DamageRolledContext) -> R:
        """Deals the damage once the attack is over: no Critical Hit doubles it."""
        if self.swept is None:
            return R.SKIPPED
        (second, die), self.swept = self.swept, None
        dealt = next(iter(ctx.thrown.amounts()))
        ctx.follow_up(DealDamage(second, Amount(die), dealt, self.owner))
        return R.APPLIED
