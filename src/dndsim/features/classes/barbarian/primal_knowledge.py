"""Primal Knowledge (XPHB 52)."""

from typing import ClassVar, Final

from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.hooks.contexts import AbilityCheckContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["PrimalKnowledge"]

_SKILLS: Final = frozenset(
    {"acrobatics", "intimidation", "perception", "stealth", "survival"}
)


class PrimalKnowledge(Feature):
    """Strength for the check's own ability on five skills while Raging, when it
    is no worse."""

    __slots__ = ()

    ID = "barbarian.primal_knowledge"
    CLASS = "Barbarian"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 52",
        "You gain proficiency in another skill of your choice from the skill list "
        "available to Barbarians at level 1. In addition, while your Rage is active, "
        "you can channel primal power when you attempt certain tasks; whenever you "
        "make an ability check using one of the following skills, you can make it as "
        "a Strength check even if it normally uses a different ability: Acrobatics, "
        "Intimidation, Perception, Stealth, or Survival. When you use this ability, "
        "your Strength represents primal power coursing through you, honing your "
        "agility, bearing, and senses.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "build: a skill chosen for a feature, and not for the class or background: "
        "the proficiency in another skill (SKILL)",
    )
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the check takes the Strength modifier and Rage's Advantage on Strength "
        "checks, and stays a check of its own ability to every other feature "
        "(CHECK-ABILITY)",
    )
    EXPECTATION = "A skill check: nobody makes one in a trial"

    @hook("on_ability_check")
    def channel(self, ctx: AbilityCheckContext) -> R:
        """Makes up the difference between the two modifiers."""
        me = self.creature
        if ctx.skill not in _SKILLS or ctx.ability is Ability.STRENGTH:
            return R.SKIPPED
        better = me.modifier(Ability.STRENGTH) - me.modifier(ctx.ability)
        if better < 0 or active_rage(me) is None:
            return R.SKIPPED
        if better:
            ctx.bonus.add(flat=better)
        ctx.grant_advantage(self.ID)
        return R.APPLIED
