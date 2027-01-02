"""Maneuvering Attack, a Battle Master maneuver (XPHB 95)."""

from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    use_maneuver,
)
from dndsim.features.params import Param
from dndsim.hooks.contexts import HitContext, MoveUpTo
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost, Condition

__all__ = ["ManeuveringAttack"]


class ManeuveringAttack(Feature):
    """A Superiority Die of damage on a hit, and a walk of half its Speed for an ally,
    by its Reaction. The owner's policy answers for an ally being willing."""

    __slots__ = ()

    ID = "maneuver.maneuvering_attack"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    PARAMS = (
        Param(
            "comrade",
            "who moves: the first of these with a Reaction left who sees or hears you",
            selects=True,
            default="allies",
        ),
        Param(
            "go",
            "where to, up to half its Speed; `hold` moves nobody",
            moves=True,
            default="hold",
        ),
    )
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with an attack roll, you can expend one Superiority "
        "Die to maneuver one of your comrades into another position. Add the "
        "Superiority Die roll to the attack's damage roll, and choose a willing "
        "creature who can see or hear you. That creature can use its Reaction to move "
        "up to half its Speed without provoking an Opportunity Attack from the target "
        "of your attack. Combat Superiority. You can use only one maneuver per "
        "attack. You have four Superiority Dice, which are d8.",
    )
    # No profile: no key says where a creature stands.
    EXPECTATION = {
        # 1d8, two on a Critical Hit; nobody walks in a trial.
        "dealt": lambda at: (
            4.5 * (21 - at.target_ac + at.strength + at.proficiency + 1) / 20
        ),
    }

    @hook("on_hit", gate=ID)
    def maneuver(self, ctx: HitContext) -> R:
        """Adds the die, and sends the ally off once the attack is over."""
        me, target = self.creature, ctx.defender
        comrades, go = ctx.choices["comrade"], ctx.choices["go"]
        die = use_maneuver(me)
        if die is None:
            return R.SKIPPED
        ctx.damage.add(dice=die)
        comrade = next((one for one in comrades if _can_answer(one, me)), None)
        if comrade is not None:
            feet = comrade.speed_ft // 2
            ctx.follow_up(MoveUpTo(comrade, feet, go, spared=(target,), reaction=True))
        return R.APPLIED


def _can_answer(one: Creature, me: Creature) -> bool:
    """Whether `one` is another on the side of `me` who can see or hear it and has a
    Reaction left. Whoever is not Deafened hears."""
    if not me.is_ally_of(one) or not one.economy.can_spend(ActionCost.REACTION):
        return False
    return one.can_see(me) or not one.has_condition(Condition.DEAFENED)
