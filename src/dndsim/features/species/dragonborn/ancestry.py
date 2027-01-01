"""The Draconic Ancestors table (XPHB 187): the damage type of each dragon."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from dndsim.rules.enums import DamageType

__all__ = ["ANCESTRY"]

ANCESTRY: Final[Mapping[str, DamageType]] = MappingProxyType(
    {
        "Black": DamageType.ACID,
        "Blue": DamageType.LIGHTNING,
        "Brass": DamageType.FIRE,
        "Bronze": DamageType.LIGHTNING,
        "Copper": DamageType.ACID,
        "Gold": DamageType.FIRE,
        "Green": DamageType.POISON,
        "Red": DamageType.FIRE,
        "Silver": DamageType.COLD,
        "White": DamageType.COLD,
    }
)
