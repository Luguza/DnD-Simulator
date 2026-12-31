"""Distracting Strike, a Battle Master maneuver (XPHB 95)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect, Stacking
from dndsim.features.base import Feature
from dndsim.features.classes.fighter.battle_master.combat_superiority import (
    use_maneuver,
)
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackDeclaredContext, HitContext
from dndsim.hooks.decorator import R, hook

__all__ = ["Distracted", "DistractingStrike"]


class Distracted(Effect):
    """Advantage on the next attack roll against its owner by anybody but its
    `caster`, which ends it."""

    __slots__ = ()

    ID = "maneuver.distracted"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 95",
        "The next attack roll against the target by an attacker other than you has "
        "Advantage if the attack is made before the start of your next turn.",
    )
    STACKING = Stacking.UNIQUE_PER_SOURCE

    @hook("on_incoming_attack_declared")
    def advantage(self, ctx: AttackDeclaredContext) -> R:
        """Gives it, and is used up whether or not the attack hits."""
        if ctx.attacker is self.caster:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        self.consume()
        return R.APPLIED


class DistractingStrike(Feature):
    """A Superiority Die of damage on a hit, and Advantage for the next to attack."""

    __slots__ = ()

    ID = "maneuver.distracting_strike"
    CLASS = "Fighter"
    SUBCLASS = "Battle Master"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 95, 93",
        "When you hit a creature with an attack roll, you can expend one Superiority "
        "Die to distract the target. Add the Superiority Die roll to the attack's "
        "damage roll. The next attack roll against the target by an attacker other "
        "than you has Advantage if the attack is made before the start of your next "
        "turn. Combat Superiority. You can use only one maneuver per attack. You have "
        "four Superiority Dice, which are d8.",
    )
    # No key says that only the next attack roll has it, and none of the owner's; nor
    # the die on the one hit.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # 1d8, two on a Critical Hit, and Advantage on the ally's one attack, with the
        # foe's bonus and dice.
        "dealt": lambda at: 4.5 * (_hit(at) + 1 / 20) + _hit(at) * _gain(at),
    }

    @hook("on_hit", gate=ID)
    def distract(self, ctx: HitContext) -> R:
        """Adds the die, and leaves `Distracted` on the target."""
        die, target = use_maneuver(self.creature), ctx.defender
        if die is None:
            return R.SKIPPED
        ctx.damage.add(dice=die)
        until = Duration.until_start_of_next_turn_of(self.owner.initiative)
        ctx.apply_effect(
            target, Distracted(target, duration=until, charges=1, caster=self.owner)
        )
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _gain(at: Any) -> float:
    """What Advantage adds to the ally's attack: h - h * h of its hits, and 39/400
    for 1/20 of its Critical Hits' second dice."""
    hit, dice = (21 - at.target_ac + at.foe_to_hit) / 20, 3.5 * at.foe_dice
    return float((dice + at.foe_flat) * hit * (1 - hit) + dice * 19 / 400)
