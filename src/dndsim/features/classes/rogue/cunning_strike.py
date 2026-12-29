"""Cunning Strike (XPHB 129): how many effects one Sneak Attack may buy, and the
dice each takes from it. `poison.py`, `trip.py` and `withdraw.py` are the effects."""

from typing import ClassVar

from dndsim.core.dice import Dice
from dndsim.creatures.creature import Creature
from dndsim.features.base import Feature
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.hooks.contexts import HitContext

__all__ = ["CunningStrike", "forgo"]


class CunningStrike(Feature):
    """Lets its owner add one effect to a Sneak Attack.

    An effect is a feature of its own, whose `on_hit` handler is gated by this
    one's id and pays through `forgo()`. The policy takes it with the `with:`
    parameter the effect declares: `with: {trip: 1}`.
    """

    __slots__ = ()

    ID = "rogue.cunning_strike"
    CLASS = "Rogue"
    LEVEL = 5
    SOURCE_REF: ClassVar[tuple[str, str]] = (
        "XPHB 129",
        "When you deal Sneak Attack damage, you can add one of the following "
        "Cunning Strike effects. Each effect has a die cost, which is the number "
        "of Sneak Attack damage dice you must forgo to add the effect. You remove "
        "the die before rolling, and the effect occurs immediately after the "
        "attack's damage is dealt. For example, if you add the Poison effect, "
        "remove 1d6 from the Sneak Attack's damage before rolling. If a Cunning "
        "Strike effect requires a saving throw, the DC equals 8 plus your "
        "Dexterity modifier and Proficiency Bonus.",
    )
    EXPECTATION = "Nothing by itself: each of its effects has a trial of its own"

    EFFECTS: ClassVar[int] = 1
    """How many effects one Sneak Attack may have."""


def forgo(ctx: HitContext, rogue: Creature, effect: str, *, dice: int) -> bool:
    """Take `dice` dice off the Sneak Attack of this hit to pay for `effect`, the
    name of its parameter, and return whether it was paid for.

    Not when the policy did not choose it, or chose more effects than `rogue` may
    add, of which it gets the first in the order the build has their features; nor
    when the hit has no Sneak Attack. For a handler that runs after Sneak
    Attack's: `order=1`.
    """
    held = rogue.dispatcher.sources()
    allowed = max((f.EFFECTS for f in held if isinstance(f, CunningStrike)), default=0)
    chosen = [name for name, value in ctx.choices.items() if value]
    if effect not in chosen[:allowed]:
        return False
    for part in ctx.damage.parts:
        if part.source == SneakAttack.ID and part.dice is not None:
            left = Dice(part.dice.count - dice, part.dice.sides)
            ctx.damage.replace(part, dice=left)
            return True
    return False
