"""`SecondBlade`, the Bonus Action attack of Psychic Blades (XPHB 136)."""

from typing import ClassVar

from dndsim.actions.attack import Attack
from dndsim.rules.enums import ActionCost

__all__ = ["SecondBlade"]


class SecondBlade(Attack):
    """One attack with a blade made for it, swung or thrown, at a Bonus
    Action."""

    __slots__ = ()

    ID: ClassVar[str] = "rogue.soulknife.psychic_blades"
    COST: ClassVar[ActionCost | None] = ActionCost.BONUS_ACTION
