"""Piercer, a General feat (XPHB 206)."""

from itertools import product
from typing import Any

from dndsim.core.dice import Dice
from dndsim.core.timeline import Reset
from dndsim.features.base import Feature
from dndsim.hooks.contexts import DamageRollContext, DamageRolledContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["Piercer"]

_PIERCING = DamageType.PIERCING


class Piercer(Feature):
    """One damage die of a Piercing attack rolled again each turn, and one more
    on its Critical Hits. The Builder applies the Ability Score
    Increase.

    The die rolled again is the one with the most to gain, on the first hit of
    the turn that has one below its average."""

    __slots__ = ()

    ID = "feat.piercer"
    SOURCE_REF = (
        "XPHB 206",
        "Ability Score Increase. Increase your Strength or Dexterity score by 1, to a "
        "maximum of 20. Puncture. Once per turn, when you hit a creature with an "
        "attack that deals Piercing damage, you can reroll one of the attack's "
        "damage dice, and you must use the new roll. Enhanced Critical. When you "
        "score a Critical Hit that deals Piercing damage to a creature, you can roll "
        "one additional damage die when determining the extra Piercing damage the "
        "target takes.",
    )
    # No profile: it is a rider on a single hit.
    EXPECTATION = {
        # The trial's rapier: 1d8, and on a Critical Hit 2d8 and one d8 more.
        "dealt": lambda at: (_hit(at) - 1 / 20) * _gain(1) + 1 / 20 * (4.5 + _gain(3)),
    }

    # After whatever rolls the weapon's dice twice, which may leave nothing low.
    @hook("on_damage_rolled", once_per=Reset.TURN, order=1)
    def puncture(self, ctx: DamageRolledContext) -> R:
        """Puncture."""
        thrown = ctx.thrown
        if not thrown.dice or _PIERCING not in thrown.amounts():
            return R.SKIPPED
        lowest = min(thrown.dice, key=lambda die: 2 * die.face - die.sides)
        # An average die is (sides + 1) / 2.
        if 2 * lowest.face >= lowest.sides + 1:
            return R.SKIPPED
        thrown.reroll(lowest)
        return R.APPLIED

    # After what other features add or change, whose dice may be the largest.
    @hook("on_damage_roll", order=1)
    def enhanced_critical(self, ctx: DamageRollContext) -> R:
        """Enhanced Critical: the largest of the attack's Piercing dice."""
        if not ctx.is_critical or _PIERCING not in ctx.damage.types:
            return R.SKIPPED
        attack = _inherited(ctx)
        sides = [
            part.dice.sides
            for part in ctx.damage.parts
            if part.dice and (part.damage_type or attack) is _PIERCING
        ]
        if not sides:
            return R.SKIPPED
        ctx.damage.add(dice=Dice(1, max(sides)), damage_type=_PIERCING, doubles=False)
        return R.APPLIED


def _inherited(ctx: DamageRollContext) -> DamageType | None:
    """The type of the parts that name none: the one no other part names, or the
    weapon's when a rider names it too."""
    types = ctx.damage.types
    if len(types) > 1:
        types -= {part.damage_type for part in ctx.damage.parts}
    if types:
        return next(iter(types))
    return None if ctx.weapon is None else ctx.weapon.damage_type


def _hit(at: Any) -> float:
    ability = max(at.strength, at.dexterity)
    return float(21 - at.target_ac + ability + at.proficiency) / 20


def _gain(dice: int) -> float:
    """What rolling the lowest of `dice` d8 again adds, on the average, when it
    is below 4.5."""
    lowest = [min(faces) for faces in product(range(1, 9), repeat=dice)]
    return sum(max(4.5 - face, 0) for face in lowest) / len(lowest)
