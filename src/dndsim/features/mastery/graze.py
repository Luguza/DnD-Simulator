"""Graze, a weapon mastery property (XPHB 214)."""

from typing import Any, ClassVar

from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.hooks.contexts import MissContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Mastery

__all__ = ["Graze"]


class Graze(Feature):
    """The attack's ability modifier as damage on a miss."""

    __slots__ = ()

    ID = "mastery.graze"
    SOURCE_REF = (
        "XPHB 214",
        "If your attack roll with this weapon misses a creature, you can deal "
        "damage to that creature equal to the ability modifier you used to make "
        "the attack roll. This damage is the same type dealt by the weapon, and "
        "the damage can be increased only by increasing the ability modifier.",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "Vulnerability doubles the damage, which the last sentence forbids: a "
        "handler at on_miss can have damage ignore Resistance and Immunity, and "
        "not Vulnerability (VULN)",
    )
    EXPECTATION = {"dealt": lambda at: at.strength * _miss(at)}

    @hook("on_miss")
    def graze(self, ctx: MissContext) -> R:
        """Deals the modifier, in the weapon's type; one of 0 or less is no
        damage."""
        modifier = self.creature.modifier(ctx.attack.ability)
        if modifier <= 0 or not uses(self.creature, ctx.attack, Mastery.GRAZE):
            return R.SKIPPED
        ctx.damage.add(flat=modifier)
        return R.APPLIED


def _miss(at: Any) -> float:
    return float(at.target_ac - 1 - at.strength - at.proficiency) / 20
