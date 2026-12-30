"""Vitality of the Tree (XPHB 56). `lifeblood.py` is what it leaves on others."""

from typing import Any, ClassVar

from dndsim.actions.base import Action
from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.classes.barbarian.world_tree.lifeblood import Lifeblood
from dndsim.features.params import Param
from dndsim.hooks.contexts import (
    Amount,
    EffectContext,
    GiveEffect,
    GiveTempHp,
    Referee,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook

__all__ = ["VitalityOfTheTree"]


class VitalityOfTheTree(Feature):
    """Temporary hit points as a Rage is entered, and for another creature each
    turn of it."""

    __slots__ = ("given",)

    ID = "barbarian.world_tree.vitality_of_the_tree"
    CLASS = "Barbarian"
    SUBCLASS = "World Tree"
    LEVEL = 3
    RIDES: ClassVar[tuple[str, ...]] = ("barbarian.rage",)
    PARAMS = (
        Param(
            "creature",
            "whom Life-Giving Force is for, the first within 10 feet",
            selects=True,
            default="nearest of allies",
        ),
    )
    SOURCE_REF = (
        "XPHB 56, 51",
        "Vitality Surge. When you activate your Rage, you gain a number of "
        "Temporary Hit Points equal to your Barbarian level. Life-Giving Force. At "
        "the start of each of your turns while your Rage is active, you can choose "
        "another creature within 10 feet of yourself to gain Temporary Hit Points. "
        "To determine the number of Temporary Hit Points, roll a number of d6s "
        "equal to your Rage Damage bonus, and add them together. If any of these "
        "Temporary Hit Points remain when your Rage ends, they vanish. Rage "
        "Damage. When you make an attack using Strength—with either a weapon or an "
        "Unarmed Strike—and deal damage to the target, you gain a bonus to the "
        "damage that increases as you gain levels as a Barbarian, as shown in the "
        "Rage Damage column of the Barbarian Features table.",
    )
    # No profile: no key is temporary hit points.
    EXPECTATION = "Temporary hit points: no measure counts them"

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        self.given: list[Lifeblood] = []

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        """Vitality Surge."""
        level = self.creature.stats.level
        referee.ask(self.ID, GiveTempHp(self.owner, Amount(flat=level)))

    @hook("on_turn_start", gate=ID)
    def life_giving_force(self, ctx: TurnContext) -> R:
        """Life-Giving Force."""
        rage, near = active_rage(self.creature), self.creature.within(10)
        chosen = [one for one in ctx.choices["creature"] if one in near]
        if rage is None or not chosen:
            return R.SKIPPED
        target = chosen[0]
        amount = ctx.roll_dice(Dice(rage.bonus, 6))
        # No more than it has already are not gained, and not to be taken back.
        if amount > target.temp_hp:
            self.given.append(Lifeblood(target))
            # In this order: the mark ends with the next temporary hit points.
            ctx.follow_up(GiveTempHp(target, Amount(flat=amount)))
            ctx.follow_up(GiveEffect(target, self.given[-1]))
        return R.APPLIED

    @hook("on_effect_expired")
    def rage_over(self, ctx: EffectContext) -> R:
        """ "If any of these Temporary Hit Points remain when your Rage ends,
        they vanish"."""
        if not (isinstance(ctx.effect, Raging) and self.given):
            return R.SKIPPED
        for mark in self.given:
            mark.vanish()
        self.given.clear()
        return R.APPLIED
