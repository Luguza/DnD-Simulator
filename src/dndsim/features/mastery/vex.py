"""Vex, a weapon mastery property (XPHB 214)."""

from typing import Any, ClassVar

from dndsim.core.timeline import Duration
from dndsim.creatures.effects import Effect
from dndsim.features.base import Feature
from dndsim.features.mastery.use import uses
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import (
    AttackDeclaredContext,
    AttackResolvedContext,
    Combatant,
)
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Mastery

__all__ = ["Vex", "Vexing"]


class Vexing(Effect):
    """Advantage on its owner's next attack roll against `target`, which ends
    it. The owner holds one for each target."""

    __slots__ = ("target",)

    ID = "mastery.vexing"
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 214",
        "you have Advantage on your next attack roll against that creature before "
        "the end of your next turn.",
    )

    def __init__(self, owner: Combatant, target: Combatant) -> None:
        until = Duration.until_end_of_next_turn_of(owner.initiative)
        super().__init__(owner, duration=until, charges=1)
        self.target = target

    @property
    def key(self) -> object:
        return (type(self), self.target)

    @hook("on_declare_attack")
    def advantage(self, ctx: AttackDeclaredContext) -> R:
        """Gives it, and is used up whether or not the attack hits."""
        if ctx.defender is not self.target:
            return R.SKIPPED
        ctx.grant_advantage(self.name)
        self.consume()
        return R.APPLIED


class Vex(Feature):
    """Vexes the creature hit and damaged."""

    __slots__ = ()

    ID = "mastery.vex"
    SOURCE_REF = (
        "XPHB 214",
        "If you hit a creature with this weapon and deal damage to the creature, "
        "you have Advantage on your next attack roll against that creature before "
        "the end of your next turn.",
    )
    # Against the one creature, and on the next attack roll alone.
    BUFF_PROFILE = Perturbation(
        advantage=True,
        duration=lambda f: Duration.until_end_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        "hit": lambda at: _hit(at) + _vexed(at) * _gain(at),
        # 1/20 of the attacks, and 39/400 of those with Advantage.
        "crit": lambda at: 1 / 20 + _vexed(at) * 19 / 400,
        # The trial's rapier deals 1d8 and Dexterity.
        "dealt": lambda at: (
            _vexed(at) * (_gain(at) * (4.5 + at.dexterity) + 4.5 * 19 / 400)
        ),
    }

    @hook("on_attack_resolved")
    def vex(self, ctx: AttackResolvedContext) -> R:
        """Leaves `Vexing` on the owner."""
        if not (ctx.outcome.is_hit and ctx.damage_dealt):
            return R.SKIPPED
        if not uses(self.creature, ctx.attack, Mastery.VEX):
            return R.SKIPPED
        ctx.apply_effect(self.owner, Vexing(self.owner, ctx.defender))
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.dexterity + at.proficiency) / 20


def _gain(at: Any) -> float:
    """What Advantage adds to the chance to hit: h - h * h."""
    return _hit(at) * (1 - _hit(at))


def _vexed(at: Any) -> float:
    """How often the one attack a round has the Advantage, over all the rounds:
    when the one before it hit, which the first has none of."""
    vexed = total = 0.0
    for _ in range(at.rounds):
        total += vexed
        vexed = _hit(at) + vexed * _gain(at)
    return float(total / at.rounds)
