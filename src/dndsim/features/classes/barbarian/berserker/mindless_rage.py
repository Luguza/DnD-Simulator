"""Mindless Rage (XPHB 54)."""

from typing import Any, ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.enter_rage import EnterRage
from dndsim.hooks.contexts import EffectContext, Referee
from dndsim.hooks.decorator import R, hook
from dndsim.hooks.registry import Phase
from dndsim.rules.enums import Condition

__all__ = ["MindlessRage"]

_CONDITIONS: Final = frozenset({Condition.CHARMED, Condition.FRIGHTENED})


class MindlessRage(Feature):
    """No Charmed or Frightened condition in a Rage."""

    __slots__ = ()

    ID = "barbarian.berserker.mindless_rage"
    CLASS = "Barbarian"
    SUBCLASS = "Berserker"
    LEVEL = 6
    RIDES: ClassVar[tuple[str, ...]] = (EnterRage.ID,)
    SOURCE_REF = (
        "XPHB 54",
        "You have Immunity to the Charmed and Frightened conditions while your Rage "
        "is active. If you're Charmed or Frightened when you enter your Rage, the "
        "condition ends on you.",
    )
    # No profile: no key is a condition kept off.
    EXPECTATION = "Charmed and Frightened: nobody gives either in a trial"

    @hook("on_effect_applied", phase=Phase.EARLY)
    def immune(self, ctx: EffectContext) -> R:
        """Refuses the conditions while the Rage is active."""
        if _CONDITIONS.isdisjoint(ctx.effect.CONDITIONS):
            return R.SKIPPED
        if active_rage(self.creature) is None:
            return R.SKIPPED
        ctx.veto(self.ID)
        return R.APPLIED

    def ride(self, command: Action[Any], referee: Referee, rng: Rng) -> None:
        """Ends the ones held."""
        effects = self.creature.effects
        for effect in tuple(effects):
            if not _CONDITIONS.isdisjoint(effect.CONDITIONS):
                effects.remove(effect)
