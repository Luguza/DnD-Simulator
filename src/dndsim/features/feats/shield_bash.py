"""The save of Shield Master's Shield Bash and what failing it does (XPHB 207)."""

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
    Push,
)
from dndsim.rules.enums import Ability

__all__ = ["bash_save"]


def bash_save(
    source: str, me: Creature, target: Combatant, *, falls: bool
) -> ForceSave:
    """The Strength save `me` forces on `target` for `source`; failed, `target`
    `falls` Prone or is pushed 5 feet."""

    def failed(one: Combatant) -> Sequence[FollowUp]:
        return (GiveEffect(one, Prone(one)) if falls else Push(one, me, 5),)

    return ForceSave(
        (target,),
        Ability.STRENGTH,
        save_dc(me, Ability.STRENGTH),
        me,
        against=Against(source, Prone.CONDITIONS if falls else frozenset()),
        on_failure=failed,
    )
