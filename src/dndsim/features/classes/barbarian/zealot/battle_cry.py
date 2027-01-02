"""`BattleCry`, the Bonus Action of Zealous Presence, `Emboldened`, which it
leaves on others, and `RestoreBattleCry` (XPHB 57)."""

from typing import ClassVar, Final

from dndsim.actions.base import Action
from dndsim.core.rng import Rng
from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect, Stacking, one_event
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    ConcentrationCheckContext,
    DeathSaveContext,
    SavingThrowContext,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import ActionCost

__all__ = ["RAGE", "BattleCry", "Emboldened", "RestoreBattleCry"]

RAGE: Final = "barbarian.rage"
"""The pool of Rages."""


class Emboldened(Effect):
    """Advantage on attack rolls and on saving throws, of which a death saving
    throw and one for Concentration are two."""

    __slots__ = ()

    ID = "barbarian.zealot.emboldened"
    STACKING: ClassVar[Stacking] = Stacking.UNIQUE_PER_SOURCE
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 57",
        "Up to ten other creatures of your choice within 60 feet of you gain "
        "Advantage on attack rolls and saving throws until the start of your next "
        "turn.",
    )

    @hook("on_declare_attack")
    def attacks(self, ctx: AttackDeclaredContext) -> R:
        """Attack rolls."""
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_saving_throw")
    def saves(self, ctx: SavingThrowContext) -> R:
        """Saving throws."""
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_death_save")
    def death_saves(self, ctx: DeathSaveContext) -> R:
        """Death saving throws."""
        ctx.grant_advantage(self.name)
        return R.APPLIED

    @hook("on_concentration_check")
    def concentration(self, ctx: ConcentrationCheckContext) -> R:
        """Saving throws to keep Concentration."""
        ctx.grant_advantage(self.name)
        return R.APPLIED


class BattleCry(Action[None]):
    """Leaves `Emboldened` on the first ten chosen within 60 feet."""

    __slots__ = ()

    ID: ClassVar[str] = "barbarian.zealot.zealous_presence"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION

    def _permits(self) -> bool:
        return self.actor.resources.can_spend(self.ID)

    def _perform(self, rng: Rng) -> None:
        actor = self.actor
        actor.resources.spend(self.ID)
        near = actor.within(60)
        heard = [one for one in self.choices["creatures"] if one in near]
        until = Duration.until_start_of_next_turn_of(actor.initiative)
        with one_event(actor):
            for one in heard[:10]:
                one.effects.apply(Emboldened(one, duration=until, caster=actor))


class RestoreBattleCry(Action[None]):
    """Expends a use of Rage to restore the use of `BattleCry`, once it is
    spent."""

    __slots__ = ()

    ID: ClassVar[str] = "barbarian.zealot.zealous_presence_restore"
    COST: ClassVar[ActionCost | None] = None

    def _permits(self) -> bool:
        resources = self.actor.resources
        return not resources.can_spend(BattleCry.ID) and resources.can_spend(RAGE)

    def _perform(self, rng: Rng) -> None:
        self.actor.resources.spend(RAGE)
        self.actor.resources.restore(BattleCry.ID)
