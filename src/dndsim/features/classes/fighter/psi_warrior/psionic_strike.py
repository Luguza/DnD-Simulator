"""Psionic Strike (XPHB 98)."""

from dndsim.core.timeline import Reset
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.fighter.psi_warrior.psionic_power import ENERGY
from dndsim.hooks.contexts import (
    Amount,
    AttackDeclaredContext,
    AttackResolvedContext,
    Combatant,
    DealDamage,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, DamageType

__all__ = ["PsionicStrike", "struck"]


class PsionicStrike(Feature):
    """Force damage after a weapon's hit, for a Psionic Energy Die, once on each
    of the owner's turns. `struck` is whom the latest attack brought it down on,
    if it did."""

    __slots__ = ("die", "struck")

    ID = "fighter.psi_warrior.psionic_strike"
    CLASS = "Fighter"
    SUBCLASS = "Psi Warrior"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 98",
        "You can propel your weapons with psionic force. Once on each of your turns, "
        "immediately after you hit a target within 30 feet of yourself with an attack "
        "and deal damage to it with a weapon, you can expend one Psionic Energy Die, "
        "rolling it and dealing Force damage to the target equal to the number rolled "
        "plus your Intelligence modifier. Psionic Power. The Psi Warrior Energy Dice "
        "table shows the die size and number of these dice you have when you reach "
        "certain Fighter levels. Some of your powers expend the Psionic Energy Die, as "
        "specified in a power's description, and you can't use a power if it requires "
        "you to use a die when all your Psionic Energy Dice are expended.",
    )
    # No profile: damage after one hit.
    EXPECTATION = {
        # On the turn's one attack, a die that a Critical Hit does not double: a
        # d6, d8 from level 5, d10 from 11 and d12 from 17.
        "dealt": lambda at: (
            (
                (3.5 + (at.level >= 5) + (at.level >= 11) + (at.level >= 17))
                + at.intelligence
            )
            * (21 - at.target_ac + at.strength + at.proficiency)
            / 20
        ),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.die = self.table_dice("Die Size")
        self.struck: Combatant | None = None

    @hook("on_declare_attack")
    def next_attack(self, ctx: AttackDeclaredContext) -> R:
        """Forgets whom the last attack struck."""
        if self.struck is None:
            return R.SKIPPED
        self.struck = None
        return R.APPLIED

    @hook("on_attack_resolved", once_per=Reset.OWN_TURN, gate=ID)
    def strike(self, ctx: AttackResolvedContext) -> R:
        """Deals the damage to a target that lives."""
        me, target = self.creature, ctx.defender
        if not me.on_own_turn or ctx.weapon in (None, UNARMED_STRIKE):
            return R.SKIPPED
        if not (ctx.outcome.is_hit and ctx.damage_dealt):
            return R.SKIPPED
        if target not in me.within(30) or not me.resources.can_spend(ENERGY):
            return R.SKIPPED
        me.resources.spend(ENERGY)
        amount = Amount(self.die, me.modifier(Ability.INTELLIGENCE))
        ctx.follow_up(DealDamage(target, amount, DamageType.FORCE, self.owner))
        self.struck = target
        return R.APPLIED


def struck(creature: Creature) -> Combatant | None:
    """Whom the latest attack of `creature` brought a Psionic Strike down on."""
    held = (f for f in creature.dispatcher.sources() if isinstance(f, PsionicStrike))
    return next((strike.struck for strike in held), None)
