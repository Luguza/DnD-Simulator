"""Elemental Attunement (XPHB 106). `attuned.py` is the state it leaves."""

from typing import Any

from dndsim.features.base import Feature
from dndsim.features.classes.monk.elements.attuned import ELEMENTS, STRIKES, Attuned
from dndsim.features.classes.monk.focus import has_point, spend_point
from dndsim.features.params import Param
from dndsim.hooks.contexts import TurnContext
from dndsim.hooks.decorator import R, hook

__all__ = ["ElementalAttunement"]


class ElementalAttunement(Feature):
    """`Attuned`, for a Focus Point as the owner's turn starts."""

    __slots__ = ()

    ID = "monk.elements.elemental_attunement"
    CLASS = "Monk"
    SUBCLASS = "Elements"
    LEVEL = 3
    PARAMS = (
        Param(
            "element",
            "the damage an Elemental Strike deals",
            options=tuple(ELEMENTS),
            default="thunder",
        ),
        Param(
            "way",
            "where it moves a target that fails the save; `none` forces no save",
            options=("away", "toward", "none"),
            default="away",
        ),
        Param("feet", "how far, up to 10 feet", default="10"),
    )
    SOURCE_REF = (
        "XPHB 106, 101",
        "At the start of your turn, you can expend 1 Focus Point to imbue yourself "
        "with elemental energy. The energy lasts for 10 minutes or until you have the "
        "Incapacitated condition. You gain the following benefits while this feature "
        "is active. Reach. When you make an Unarmed Strike, your reach is 10 feet "
        "greater than normal, as elemental energy extends from you. Elemental Strikes. "
        "Whenever you hit with your Unarmed Strike, you can cause it to deal your "
        "choice of Acid, Cold, Fire, Lightning, or Thunder damage rather than its "
        "normal damage type. When you deal one of these types with it, you can also "
        "force the target to make a Strength saving throw. On a failed save, you can "
        "move the target up to 10 feet toward or away from you, as elemental energy "
        "swirls around it. Monk's Focus. Some features that use Focus Points require "
        "your target to make a saving throw. The save DC equals 8 plus your Wisdom "
        "modifier and Proficiency Bonus.",
    )
    # No profile: no key is a reach, a damage type or where a creature stands.
    EXPECTATION = {"foe_save_failed": lambda at: _fail(at)}

    @classmethod
    def provides(cls) -> frozenset[str]:
        """Its own id and that of the strikes."""
        return super().provides() | {STRIKES}

    @hook("on_turn_start", gate=ID)
    def attune(self, ctx: TurnContext) -> R:
        """Expends the point, unless the last one still lasts."""
        me = self.creature
        if any(isinstance(effect, Attuned) for effect in me.effects):
            return R.SKIPPED
        if me.incapacitated or not has_point(me):
            return R.SKIPPED
        spend_point(me)
        ctx.apply_effect(me, Attuned(me))
        return R.APPLIED


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, Wisdom and proficiency."""
    return float(7 + at.wisdom + at.proficiency - at.foe_saves["strength"]) / 20
