"""The save of Telekinetic Thrust and what failing it does (XPHB 99)."""

from collections.abc import Sequence

from dndsim.conditions.prone import Prone
from dndsim.creatures.creature import Creature
from dndsim.engine.saves import save_dc
from dndsim.hooks.contexts import (
    Against,
    Combatant,
    FollowUp,
    ForceSave,
    GiveEffect,
    Pull,
    Push,
)
from dndsim.rules.enums import Ability

__all__ = ["thrust_save"]


def thrust_save(
    source: str, me: Creature, target: Combatant, *, thrust: str, feet: float
) -> ForceSave:
    """The Strength save `me` forces on `target` for `source`; failed, it is
    `"prone"`, or moved up to `feet`, 10 at most, `"away"` from `me` or `"toward"` it.
    """
    falls, far = thrust == "prone", min(int(feet), 10)

    def failed(one: Combatant) -> Sequence[FollowUp]:
        if falls:
            return (GiveEffect(one, Prone(one)),)
        return (Push(one, me, far) if thrust == "away" else Pull(one, me, far),)

    return ForceSave(
        (target,),
        Ability.STRENGTH,
        save_dc(me, Ability.INTELLIGENCE),
        me,
        against=Against(source, Prone.CONDITIONS if falls else frozenset()),
        on_failure=failed,
    )
