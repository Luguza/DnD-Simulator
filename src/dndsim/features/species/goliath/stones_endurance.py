"""Stone's Endurance, the boon of a Stone Giant's descendant (XPHB 192)."""

from itertools import product
from typing import Any

from dndsim.features.base import Feature
from dndsim.features.params import Param
from dndsim.features.perturbation import Perturbation, Reduced
from dndsim.features.species.goliath.giant_ancestry import has_use, spend_use
from dndsim.hooks.contexts import Amount, IncomingDamageContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.enums import Ability, ActionCost

__all__ = ["StonesEndurance"]


class StonesEndurance(Feature):
    """A Reaction and a use that take 1d12 and the Constitution modifier off any
    damage."""

    __slots__ = ()

    ID = "species.goliath.stones_endurance"
    LINEAGES = ("Stone Giant",)
    PARAMS = (Param("least", "the least damage worth a use", default="1"),)
    SOURCE_REF = (
        "XPHB 192",
        "Choose one of the following benefits—a supernatural boon from your ancestry; "
        "you can use the chosen benefit a number of times equal to your Proficiency "
        "Bonus, and you regain all expended uses when you finish a Long Rest: Stone's "
        "Endurance (Stone Giant). When you take damage, you can take a Reaction to "
        "roll 1d12. Add your Constitution modifier to the number rolled and reduce "
        "the damage by that total.",
    )
    # For a use, which no key says.
    BUFF_PROFILE = Perturbation(
        damage_taken=lambda f: Reduced(Amount("1d12", f.modifier)),
    )
    EXPECTATION = {"taken": lambda at: -_kept_off(at)}

    @property
    def modifier(self) -> int:
        """Constitution's."""
        return self.creature.modifier(Ability.CONSTITUTION)

    # After a feature that makes the owner immune.
    @hook("on_incoming_damage", order=1, costs=ActionCost.REACTION, gate=ID)
    def endure(self, ctx: IncomingDamageContext) -> R:
        """Reduces the damage, if there is any."""
        me, immune = self.creature, ctx.mitigation.immunities
        taken = sum(n for kind, n in ctx.amounts.items() if kind not in immune)
        if taken < max(ctx.choices["least"], 1) or not has_use(me):
            return R.SKIPPED
        spend_use(me)
        off = ctx.roll_dice("1d12") + self.modifier
        # A modifier of -1 can leave nothing to take off.
        if off > 0:
            ctx.reduce(flat=off)
        return R.APPLIED


def _kept_off(at: Any) -> float:
    """What one Reaction a round, while the uses last, keeps off the first of the
    foe's two attacks on the owner to hit, no more than the hit deals."""
    hit = (21 - at.own_ac + at.foe_to_hit) / 20
    plain, critical = _off(at, at.foe_dice), _off(at, 2 * at.foe_dice)
    first = plain + 1 / 20 / hit * (critical - plain)
    return float((1 - (1 - hit) ** 2) * first)


def _off(at: Any, dice: int) -> float:
    """Off a hit of `dice` d6s."""
    dealt = [sum(faces) + at.foe_flat for faces in product(range(1, 7), repeat=dice)]
    kept = [
        min(damage, face + at.constitution) for damage in dealt for face in range(1, 13)
    ]
    return float(sum(kept) / len(kept))
