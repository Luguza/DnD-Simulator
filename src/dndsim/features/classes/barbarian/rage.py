"""Rage (XPHB 51): the uses, and entering or extending it for a Bonus Action."""

from dndsim.creatures.creature import Creature
from dndsim.creatures.resources import ALL, Recovery, ResourceSpec
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.raging import Raging
from dndsim.features.params import FeatureParams, Scaling
from dndsim.hooks.contexts import TurnContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost
from dndsim.rules.enums import RecoveryTrigger as On

__all__ = ["RAGES", "RAGE_DAMAGE", "Rage"]

RAGES = Scaling("Barbarian", "Rages")
RAGE_DAMAGE = Scaling("Barbarian", "Rage Damage")


class Rage(Feature):
    """Spends a use to apply `Raging`, or extends the one held; the APL answers
    `barbarian.rage` and `barbarian.extend_rage` at the start of the turn."""

    __slots__ = ("bonus",)
    ID = "barbarian.rage"
    source_ref = (
        "XPHB 51",
        "You can enter it as a Bonus Action if you aren't wearing Heavy armor. "
        "You can enter your Rage the number of times shown for your Barbarian "
        "level in the Rages column of the Barbarian Features table. You regain "
        "one expended use when you finish a Short Rest, and you regain all "
        "expended uses when you finish a Long Rest. [...] Damage Resistance. "
        "You have Resistance to Bludgeoning, Piercing, and Slashing damage. "
        "Rage Damage. When you make an attack using Strength—with either a "
        "weapon or an Unarmed Strike—and deal damage to the target, you gain a "
        "bonus to the damage that increases as you gain levels as a Barbarian, "
        "as shown in the Rage Damage column of the Barbarian Features table. "
        "Strength Advantage. You have Advantage on Strength checks and Strength "
        "saving throws. [...] Duration. The Rage lasts until the end of your "
        "next turn, and it ends early if you don Heavy armor or have the "
        "Incapacitated condition. If your Rage is still active on your next "
        "turn, you can extend the Rage for another round by doing one of the "
        "following: Make an attack roll against an enemy. Force an enemy to "
        "make a saving throw. Take a Bonus Action to extend your Rage. Each "
        "time the Rage is extended, it lasts until the end of your next turn.",
    )
    NEEDS_HOOK = (
        "nothing casts a spell or concentrates before w5a (ROADMAP.md § The W0 "
        "debt register #88): \"No Concentration or Spells. You can't maintain "
        "Concentration, and you can't cast spells.\"",
    )
    APPROXIMATED = (
        "a Rage extended every round does not end at ten minutes, which no "
        'encounter lasts: "You can maintain a Rage for up to 10 minutes."',
    )

    def __init__(self, owner: Creature, params: FeatureParams) -> None:
        super().__init__(owner, params)
        self.bonus = params.number(RAGE_DAMAGE)
        back = (Recovery(On.SHORT_REST, 1), Recovery(On.LONG_REST, ALL))
        owner.resources.add(ResourceSpec(self.ID, "Rage", params.number(RAGES), back))

    def raging(self) -> Raging | None:
        """The `Raging` the owner holds, or `None`."""
        for effect in self.owner.effects:
            if isinstance(effect, Raging):
                return effect
        return None

    @hook("on_turn_start", costs=ActionCost.BONUS_ACTION, gate="barbarian.rage")
    def enter(self, ctx: TurnContext) -> R:
        owner = self.owner
        # Trap: heavy armour is the one shape that adds no ability modifier.
        heavy = not owner.armour.abilities
        if heavy or self.raging() or not owner.resources.can_spend(self.ID):
            return R.SKIPPED
        owner.resources.spend(self.ID)
        ctx.apply_effect(owner, Raging(owner, self.bonus))
        return R.APPLIED

    @hook("on_turn_start", costs=ActionCost.BONUS_ACTION, gate="barbarian.extend_rage")
    def extend(self, ctx: TurnContext) -> R:
        raging = self.raging()
        if raging is None:
            return R.SKIPPED
        raging.refresh()
        return R.APPLIED
