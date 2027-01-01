"""Self-Restoration (XPHB 103)."""

from typing import ClassVar, Final

from dndsim.features.base import Feature
from dndsim.features.params import Param
from dndsim.hooks.contexts import TurnContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Condition

__all__ = ["SelfRestoration"]

_CONDITIONS: Final = {
    str(each.value): each
    for each in (Condition.FRIGHTENED, Condition.POISONED, Condition.CHARMED)
}


class SelfRestoration(Feature):
    """One of three conditions ends at the end of each of the owner's turns."""

    __slots__ = ()

    ID = "monk.self_restoration"
    CLASS = "Monk"
    LEVEL = 10
    PARAMS = (
        Param(
            "first",
            "the condition to remove if the owner has more than one",
            options=tuple(_CONDITIONS),
            default="frightened",
        ),
    )
    SOURCE_REF = (
        "XPHB 103",
        "Through sheer force of will, you can remove one of the following conditions "
        "from yourself at the end of each of your turns: Charmed, Frightened, or "
        "Poisoned. In addition, forgoing food and drink doesn't give you levels of "
        "Exhaustion.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no fight lasts for days, and nobody goes hungry in one: no Exhaustion from "
        "forgoing food and drink (#new DAYS)",
    )
    # No profile: no key is a condition ended.
    EXPECTATION = "Charmed, Frightened and Poisoned: nobody gives any in a trial"

    @hook("on_turn_end", gate=ID)
    def restore(self, ctx: TurnContext) -> R:
        """Ends the one chosen, or else another of the three, whoever gave it."""
        effects = self.creature.effects
        chosen = _CONDITIONS[ctx.choices["first"]]
        held = [
            each
            for each in (chosen, *_CONDITIONS.values())
            if self.creature.has_condition(each)
        ]
        if not held:
            return R.SKIPPED
        for effect in tuple(effects):
            if held[0] in effect.CONDITIONS:
                effects.remove(effect)
        return R.APPLIED
