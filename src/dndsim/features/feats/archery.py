"""Archery, a Fighting Style feat (XPHB 209)."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackDeclaredContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Archery"]


class Archery(Feature):
    """+2 to attack rolls with a Ranged weapon, which a thrown Melee weapon is
    not."""

    __slots__ = ()

    ID = "feat.archery"
    SOURCE_REF = (
        "XPHB 209",
        "You gain a +2 bonus to attack rolls you make with Ranged weapons.",
    )
    # With Ranged weapons alone, which no key says.
    BUFF_PROFILE = Perturbation(to_hit=2)
    EXPECTATION = {
        "hit": lambda at: _hit(at) + 2 / 20,
        # The trial's longbow deals 1d8 and Dexterity.
        "dealt": lambda at: 2 / 20 * (4.5 + at.dexterity),
    }

    @hook("on_declare_attack")
    def aim(self, ctx: AttackDeclaredContext) -> R:
        """Adds the bonus."""
        if ctx.weapon is None or not ctx.weapon.ranged:
            return R.SKIPPED
        ctx.bonus.add(flat=2)
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20
