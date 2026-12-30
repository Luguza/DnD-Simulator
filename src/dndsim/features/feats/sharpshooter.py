"""Sharpshooter, a General feat (XPHB 207)."""

from typing import Any, ClassVar

from dndsim.features.base import Feature
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import CLOSE_COMBAT, LONG_RANGE

__all__ = ["Sharpshooter"]


class Sharpshooter(Feature):
    """No Disadvantage on an attack with a Ranged weapon, which a thrown Melee
    weapon is not, for an enemy within 5 feet or for long range. The Builder
    applies the Ability Score Increase."""

    __slots__ = ()

    ID = "feat.sharpshooter"
    SOURCE_REF = (
        "XPHB 207",
        "Ability Score Increase. Increase your Dexterity score by 1, to a maximum "
        "of 20. Bypass Cover. Your ranged attacks with weapons ignore Half Cover and "
        "Three-Quarters Cover. Firing in Melee. Being within 5 feet of an enemy "
        "doesn't impose Disadvantage on your attack rolls with Ranged weapons. Long "
        "Shots. Attacking at long range doesn't impose Disadvantage on your attack "
        "rolls with Ranged weapons.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "on_declare_attack: nothing on the field gives cover, and no bonus to AC "
        "says that it is cover: Bypass Cover (COVER)",
    )
    # No profile: no key takes away a Disadvantage of the owner's own.
    EXPECTATION = {
        "hit": lambda at: _hit(at),
        # The trial's longbow, 1d8, fired beside the foe: the hits Disadvantage
        # would lose, h - h * h, and the second die of 1/20 - 1/400 Critical Hits.
        "dealt": lambda at: (
            _hit(at) * (1 - _hit(at)) * (4.5 + at.dexterity) + 4.5 * 19 / 400
        ),
    }

    @hook("on_declare_attack")
    def shoot(self, ctx: AttackDeclaredContext) -> R:
        """Firing in Melee and Long Shots."""
        if ctx.weapon is None or not ctx.weapon.ranged:
            return R.SKIPPED
        # Each is written "<source>: <reason>".
        ignored = (CLOSE_COMBAT, LONG_RANGE)
        if not any(each.endswith(ignored) for each in ctx.disadvantage_sources):
            return R.SKIPPED
        for reason in ignored:
            ctx.ignore_disadvantage(reason)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20
