"""Sap, a weapon mastery property (XPHB 214)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect, Stacking
from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackDeclaredContext, HitContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Mastery

__all__ = ["Sap", "Sapped"]


class Sapped(Effect):
    """Disadvantage on its owner's next attack roll, which ends it."""

    __slots__ = ()

    ID = "mastery.sapped"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 214",
        "that creature has Disadvantage on its next attack roll before the start "
        "of your next turn.",
    )
    # Each wielder's has a deadline of its own, and one attack roll ends them all.
    STACKING = Stacking.UNIQUE_PER_SOURCE

    @hook("on_declare_attack")
    def disadvantage(self, ctx: AttackDeclaredContext) -> R:
        """Imposes it, and is used up whether or not the attack hits."""
        ctx.impose_disadvantage(self.name)
        self.consume()
        return R.APPLIED


class Sap(Feature):
    """Saps the creature hit."""

    __slots__ = ()

    ID = "mastery.sap"
    SOURCE_REF = (
        "XPHB 214",
        "If you hit a creature with this weapon, that creature has Disadvantage on "
        "its next attack roll before the start of your next turn.",
    )
    # No key says that only the next attack roll has it.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # Of the foe's attacks on the owner, two a turn, the first has it.
        "foe_hit": lambda at: _foe_hit(at) - _hit(at) * _lost(at) / 2,
        # The hits it turns, and the second dice of 1/20 - 1/400 Critical Hits.
        "taken": lambda at: (
            -_hit(at)
            * (
                _lost(at) * (3.5 * at.foe_dice + at.foe_flat)
                + 3.5 * at.foe_dice * 19 / 400
            )
        ),
    }

    @hook("on_hit")
    def sap(self, ctx: HitContext) -> R:
        """Leaves `Sapped` on the target."""
        if not uses(self.creature, ctx.attack, Mastery.SAP):
            return R.SKIPPED
        until = Duration.until_start_of_next_turn_of(self.owner.initiative)
        ctx.apply_effect(
            ctx.defender,
            Sapped(ctx.defender, duration=until, charges=1, caster=self.owner),
        )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _foe_hit(at: Any) -> float:
    return float(21 - at.own_ac + at.foe_to_hit) / 20


def _lost(at: Any) -> float:
    """What Disadvantage takes from an attack's chance to hit: h - h * h."""
    return _foe_hit(at) * (1 - _foe_hit(at))
