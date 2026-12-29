"""Cunning Strike (XPHB 129): how many effects one Sneak Attack may buy, and the
dice each takes from it."""

from typing import ClassVar

from dndsim.core.dice import Dice
from dndsim.core.timeline import TimeKey
from dndsim.creatures.creature import Creature
from dndsim.features.base import NO_TABLES, Feature, Tables
from dndsim.features.classes.rogue.sneak_attack import SneakAttack
from dndsim.hooks.contexts import HitContext

__all__ = ["CunningStrike", "forgo"]


class CunningStrike(Feature):
    """Lets its owner add one effect to a Sneak Attack.

    An effect is a feature of its own, whose `on_hit` handler is gated by this
    one's id and pays through `forgo()`. The policy takes it with the `with:`
    parameter the effect declares: `with: {trip: 1}`.
    """

    __slots__ = ("added", "added_on")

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

    def __init__(self, owner: Creature, *, tables: Tables = NO_TABLES) -> None:
        super().__init__(owner, tables=tables)
        # A turn has one Sneak Attack, so its effects are counted by the turn.
        self.added = 0
        self.added_on: TimeKey | None = None


def forgo(ctx: HitContext, rogue: Creature, effect: str, *, dice: int) -> bool:
    """Take `dice` dice off the Sneak Attack of this hit to pay for `effect`, the
    name of its parameter, and return whether it was paid for.

    Not when the policy did not choose it, when the hit has no Sneak Attack, or
    when it has as many effects as `rogue` may add: of more that are chosen, the
    first that can be paid for get it, in the order the build has their features.
    For a handler that runs after Sneak Attack's: `order=1`.
    """
    held = [f for f in rogue.dispatcher.sources() if isinstance(f, CunningStrike)]
    if not held or not ctx.choices.get(effect):
        return False
    strike, turn = max(held, key=lambda f: f.EFFECTS), rogue.effects.now
    added = strike.added if strike.added_on == turn else 0
    if added == strike.EFFECTS:
        return False
    for part in ctx.damage.parts:
        if part.source == SneakAttack.ID and part.dice is not None:
            left = Dice(part.dice.count - dice, part.dice.sides)
            ctx.damage.replace(part, dice=left)
            strike.added, strike.added_on = added + 1, turn
            return True
    return False
