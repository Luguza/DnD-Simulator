"""Slasher, a General feat (XPHB 208)."""

from typing import Any

from dndsim.core.timeline import Duration, Reset
from dndsim.features.base import Feature
from dndsim.features.feats.slashed import Gashed, Hamstrung
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import DamageRolledContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import DamageType

__all__ = ["Slasher"]


class Slasher(Feature):
    """10 feet off the Speed of a creature hit for Slashing damage, on the first
    such hit of a turn, and Disadvantage after a Critical Hit. The Builder
    applies the Ability Score Increase.

    Both handlers wait for the damage roll, when the attack's damage types are
    settled."""

    __slots__ = ()

    ID = "feat.slasher"
    SOURCE_REF = (
        "XPHB 208",
        "Ability Score Increase. Increase your Strength or Dexterity score by 1, to a "
        "maximum of 20. Hamstring. Once per turn when you hit a creature with an "
        "attack that deals Slashing damage, you can reduce the Speed of that "
        "creature by 10 feet until the start of your next turn. Enhanced Critical. "
        "When you score a Critical Hit that deals Slashing damage to a creature, it "
        "has Disadvantage on attack rolls until the start of your next turn.",
    )
    # After a Critical Hit alone, which no key says; nor does one take 10 feet
    # off whatever Speed a creature has.
    DEBUFF_PROFILE = Perturbation(
        their_disadvantage=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # One attack a round, and after a Critical Hit the foe has it on all it
        # does: two attacks on the owner and two on the ally, whose AC is the foe's.
        "foe_hit": lambda at: _foe_hit(at, at.own_ac) - at.crit * _lost(at, at.own_ac),
        "taken": lambda at: (
            -2 * at.crit * (_kept_off(at, at.own_ac) + _kept_off(at, at.target_ac))
        ),
    }

    @hook("on_damage_rolled", once_per=Reset.TURN)
    def hamstring(self, ctx: DamageRolledContext) -> R:
        """Hamstring."""
        if DamageType.SLASHING not in ctx.thrown.amounts():
            return R.SKIPPED
        foe, until = ctx.defender, self._until()
        ctx.apply_effect(foe, Hamstrung(foe, duration=until, caster=self.owner))
        return R.APPLIED

    @hook("on_damage_rolled")
    def enhanced_critical(self, ctx: DamageRolledContext) -> R:
        """Enhanced Critical."""
        if not ctx.is_critical or DamageType.SLASHING not in ctx.thrown.amounts():
            return R.SKIPPED
        foe, until = ctx.defender, self._until()
        ctx.apply_effect(foe, Gashed(foe, duration=until, caster=self.owner))
        return R.APPLIED

    def _until(self) -> Duration:
        return Duration.until_start_of_next_turn_of(self.owner.initiative)


def _foe_hit(at: Any, ac: int) -> float:
    return float(21 - ac + at.foe_to_hit) / 20


def _lost(at: Any, ac: int) -> float:
    """What Disadvantage takes from an attack's chance to hit: h - h * h."""
    return _foe_hit(at, ac) * (1 - _foe_hit(at, ac))


def _kept_off(at: Any, ac: int) -> float:
    """What it takes from one attack's damage: the hits it turns, and the second
    dice of 1/20 - 1/400 Critical Hits."""
    dice = 3.5 * at.foe_dice
    return float(_lost(at, ac) * (dice + at.foe_flat) + dice * 19 / 400)
