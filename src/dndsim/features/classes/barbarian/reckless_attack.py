"""Reckless Attack (XPHB 52). `reckless.py` is the state it leaves."""

from typing import Any

from dndsim.core.timeline import Duration
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.barbarian.reckless import Reckless
from dndsim.features.perturbation import Perturbation
from dndsim.hooks.contexts import AttackDeclaredContext, AttackRollContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability

__all__ = ["RecklessAttack"]


class RecklessAttack(Feature):
    """Offered at the first attack roll of each of the owner's turns and at no
    later one, taken or not."""

    __slots__ = ("rolled_in",)

    ID = "barbarian.reckless_attack"
    CLASS = "Barbarian"
    LEVEL = 2
    SOURCE_REF = (
        "XPHB 52",
        "You can throw aside all concern for defense to attack with increased "
        "ferocity. When you make your first attack roll on your turn, you can decide "
        "to attack recklessly. Doing so gives you Advantage on attack rolls using "
        "Strength until the start of your next turn, but attack rolls against you "
        "have Advantage during that time.",
    )
    # On attack rolls using Strength alone, which no key says.
    BUFF_PROFILE = Perturbation(
        advantage=True,
        advantage_against=True,
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # Two d20s for one: a miss only if both miss.
        "hit": lambda at: 1 - (1 - _hit(at)) ** 2,
        "foe_hit": lambda at: 1 - (1 - _foe_hit(at)) ** 2,
        # The trial's greatsword once a round, and the foe's two attacks on the owner.
        "dealt": lambda at: _gain(_hit(at), 7, at.strength),
        "taken": lambda at: 2 * _gain(_foe_hit(at), 3.5 * at.foe_dice, at.foe_flat),
    }

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # The round of the owner's last turn with an attack roll made on it.
        self.rolled_in: int | None = None

    @hook("on_declare_attack", gate=ID)
    def decide(self, ctx: AttackDeclaredContext) -> R:
        """Leaves `Reckless`, which does not act on this attack itself."""
        me = self.creature
        if not me.on_own_turn or self.rolled_in == me.effects.now.round:
            return R.SKIPPED
        until = Duration.until_start_of_next_turn_of(me.initiative)
        ctx.apply_effect(me, Reckless(me, duration=until))
        if ctx.ability is Ability.STRENGTH:
            ctx.grant_advantage(self.ID)
        return R.APPLIED

    @hook("on_attack_rolled")
    def rolled(self, ctx: AttackRollContext) -> R:
        """Remembers that this turn's first attack roll is made."""
        me = self.creature
        if not me.on_own_turn or self.rolled_in == me.effects.now.round:
            return R.SKIPPED
        self.rolled_in = me.effects.now.round
        return R.APPLIED


def _hit(at: Any) -> float:
    return float(21 - at.target_ac + at.strength + at.proficiency) / 20


def _foe_hit(at: Any) -> float:
    return float(21 - at.own_ac + at.foe_to_hit) / 20


def _gain(hit: float, dice: float, flat: float) -> float:
    """What Advantage adds to an attack: h - h * h more hits, and 39/400 for 1/20
    of its Critical Hits' second dice."""
    return (dice + flat) * hit * (1 - hit) + dice * 19 / 400
