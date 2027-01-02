"""`Attuned`, what Elemental Attunement leaves on the Monk (XPHB 106)."""

from typing import ClassVar, Final

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.creatures.effects import Effect
from dndsim.creatures.stats import UNARMED_STRIKE, Weapon
from dndsim.features.classes.monk.focus import focus_dc
from dndsim.hooks.contexts import (
    Against,
    AttackResolvedContext,
    Combatant,
    ConditionContext,
    DamageRollContext,
    ForceSave,
    Pull,
    Push,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import CELL_SIZE_FT
from dndsim.rules.enums import Ability, DamageType

__all__ = ["ELEMENTS", "STRIKES", "Attuned"]

STRIKES: Final = "monk.elements.elemental_strikes"
"""The id that says what an Elemental Strike does."""

ELEMENTS: Final = {
    str(each.value): each
    for each in (
        DamageType.ACID,
        DamageType.COLD,
        DamageType.FIRE,
        DamageType.LIGHTNING,
        DamageType.THUNDER,
    )
}


class Attuned(Effect):
    """10 feet more reach and a choice of damage for the Unarmed Strike, until its
    owner is Incapacitated. `moving` is which way and how far the strike being made
    moves its target, if it does."""

    __slots__ = ("creature", "moving")

    ID = "monk.elements.attuned"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 106",
        "The energy lasts for 10 minutes or until you have the Incapacitated "
        "condition. Reach. When you make an Unarmed Strike, your reach is 10 feet "
        "greater than normal, as elemental energy extends from you. Elemental "
        "Strikes. Whenever you hit with your Unarmed Strike, you can cause it to deal "
        "your choice of Acid, Cold, Fire, Lightning, or Thunder damage rather than its "
        "normal damage type. When you deal one of these types with it, you can also "
        "force the target to make a Strength saving throw. On a failed save, you can "
        "move the target up to 10 feet toward or away from you, as elemental energy "
        "swirls around it.",
    )

    def __init__(self, owner: Creature) -> None:
        super().__init__(owner, duration=Duration.minutes(10), caster=owner)
        self.creature = owner
        self.moving: tuple[str, int] | None = None

    def reach_bonus_ft(self, weapon: Weapon) -> int:
        """Reach."""
        return 10 if weapon == UNARMED_STRIKE else 0

    # After Empowered Strikes, whose Force damage is none of the five.
    @hook("on_damage_roll", order=1, gate=STRIKES)
    def imbue(self, ctx: DamageRollContext) -> R:
        """Makes the strike deal the type chosen."""
        if ctx.weapon != UNARMED_STRIKE:
            return R.SKIPPED
        ctx.damage.retype(ELEMENTS[ctx.choices["element"]])
        way, feet = ctx.choices["way"], min(int(ctx.choices["feet"]), 10)
        if way != "none" and feet >= CELL_SIZE_FT:
            self.moving = way, feet
        return R.APPLIED

    @hook("on_attack_resolved")
    def swirl(self, ctx: AttackResolvedContext) -> R:
        """Forces the save, if any of that damage was dealt."""
        moving, self.moving = self.moving, None
        if moving is None or not ctx.damage_dealt:
            return R.SKIPPED
        (way, feet), me = moving, self.creature
        move = Push if way == "away" else Pull

        def moved(one: Combatant) -> tuple[Push | Pull]:
            return (move(one, me, feet),)

        ability, dc, why = Ability.STRENGTH, focus_dc(me), Against(STRIKES)
        ctx.follow_up(ForceSave((ctx.defender,), ability, dc, me, why, moved))
        return R.APPLIED

    @hook("on_condition_gained")
    def fade(self, ctx: ConditionContext) -> R:
        """Ends it once its owner is Incapacitated."""
        if not self.creature.incapacitated:
            return R.SKIPPED
        self.creature.effects.remove(self)
        return R.APPLIED
