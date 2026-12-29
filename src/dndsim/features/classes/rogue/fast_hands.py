"""Fast Hands (XPHB 137)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["FastHands"]


class FastHands(Feature):
    """Nothing it makes a Bonus Action of is in the simulator."""

    __slots__ = ()

    ID = "rogue.thief.fast_hands"
    CLASS = "Rogue"
    SUBCLASS = "Thief"
    LEVEL = 3
    SOURCE_REF = (
        "XPHB 137",
        "As a Bonus Action, you can do one of the following. Sleight of Hand. Make "
        "a Dexterity (Sleight of Hand) check to pick a lock or disarm a trap with "
        "Thieves' Tools or to pick a pocket. Use an Object. Take the Utilize "
        "action, or take the Magic action to use a magic item that requires that "
        "action.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "no lock, trap or pocket is on the field: the Dexterity (Sleight of Hand) "
        "check as a Bonus Action (ACTION)",
        "no Command is the Utilize action, and no object needs one: taking it as "
        "a Bonus Action (ACTION)",
        "no Command is the Magic action, and magic items are out of scope: using "
        "one as a Bonus Action (ACTION)",
    )
    EXPECTATION = "Locks, traps, pockets and objects: a trial has none"
