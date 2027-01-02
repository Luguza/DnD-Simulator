"""Branches of the Tree (XPHB 56). `entwined.py` is where it brings its target, and
what holds it there."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.engine.saves import save_dc
from dndsim.features.base import Feature
from dndsim.features.classes.barbarian.active_rage import active_rage
from dndsim.features.classes.barbarian.world_tree.entwined import (
    Entwined,
    space_beside,
)
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Save
from dndsim.hooks.contexts import (
    Against,
    Combatant,
    ForceSave,
    GiveEffect,
    Teleport,
    TurnContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, ActionCost

__all__ = ["BranchesOfTheTree"]


class BranchesOfTheTree(Feature):
    """A Reaction that brings a creature whose turn starts to the owner's side."""

    __slots__ = ()

    ID = "barbarian.world_tree.branches_of_the_tree"
    CLASS = "Barbarian"
    SUBCLASS = "World Tree"
    LEVEL = 6
    PARAMS = (
        Param("creatures", "whose turns to answer", selects=True, default="enemies"),
        Param("hold", "whether to reduce its Speed to 0", default="1"),
    )
    SOURCE_REF = (
        "XPHB 56",
        "Whenever a creature you can see starts its turn within 30 feet of you "
        "while your Rage is active, you can take a Reaction to summon spectral "
        "branches of the World Tree around it. The target must succeed on a "
        "Strength saving throw (DC 8 plus your Strength modifier and Proficiency "
        "Bonus) or be teleported to an unoccupied space you can see within 5 feet "
        "of yourself or in the nearest unoccupied space you can see. After the "
        "target teleports, you can reduce its Speed to 0 until the end of the "
        "current turn.",
    )
    # "You can see" of the space: the field is open, so whoever sees the target
    # sees every space beside itself.
    APPROXIMATED: ClassVar[tuple[str, ...]] = (
        "the target appears in the free space nearest to the owner, and of those as "
        "near in the one nearest to where it stood, not in the one the player "
        "likes: no `Param` names a square (SQUARE)",
    )
    # Where the teleport leaves the target is no key's.
    DEBUFF_PROFILE = Perturbation(
        speed=0,
        targets="target",
        duration=Duration.until_end_of_current_turn(),
        save=lambda f: Save(Ability.STRENGTH, save_dc(f.creature, Ability.STRENGTH)),
    )
    EXPECTATION = {"foe_save_failed": lambda at: _fail(at)}

    @hook("on_observed_turn_start", costs=ActionCost.REACTION, gate=ID)
    def branches(self, ctx: TurnContext) -> R:
        """Forces the save, and brings the target over on a failure."""
        me, target, hold = self.creature, ctx.creature, bool(ctx.choices["hold"])
        if active_rage(me) is None or target not in ctx.choices["creatures"]:
            return R.SKIPPED
        if me.distance_to(target) > 30 or not me.can_see(target):
            return R.SKIPPED
        ctx.follow_up(
            ForceSave(
                (target,),
                Ability.STRENGTH,
                save_dc(me, Ability.STRENGTH),
                self.owner,
                against=Against(self.ID),
                on_failure=lambda one: self._bring(one, hold=hold),
            )
        )
        return R.APPLIED

    def _bring(
        self, target: Combatant, *, hold: bool
    ) -> tuple[Teleport | GiveEffect, ...]:
        brought = Teleport(target, space_beside(self.creature, target))
        rest = Duration.until_end_of_current_turn()
        held = GiveEffect(target, Entwined(target, duration=rest, caster=self.owner))
        return (brought, held) if hold else (brought,)


def _fail(at: Any) -> float:
    """A d20 and the foe's bonus under 8, Strength and proficiency."""
    return float(7 + at.strength + at.proficiency - at.foe_saves["strength"]) / 20
