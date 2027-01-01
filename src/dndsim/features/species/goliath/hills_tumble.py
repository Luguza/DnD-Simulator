"""Hill's Tumble, the boon of a Hill Giant's descendant (XPHB 192)."""

from typing import Any

from dndsim.conditions.prone import Prone
from dndsim.core.timeline import Duration
from dndsim.features.base import Feature
from dndsim.features.perturbation import Perturbation
from dndsim.features.species.goliath.giant_ancestry import has_use, spend_use, struck
from dndsim.hooks.contexts import AttackResolvedContext
from dndsim.hooks.decorator import R, hook
from dndsim.rules.constants import SIZE_ORDER
from dndsim.rules.enums import Condition, Size

__all__ = ["HillsTumble"]


class HillsTumble(Feature):
    """Prone, with no save, after a hit that dealt damage, for a use."""

    __slots__ = ()

    ID = "species.goliath.hills_tumble"
    LINEAGES = ("Hill Giant",)
    SOURCE_REF = (
        "XPHB 192",
        "Choose one of the following benefits—a supernatural boon from your ancestry; "
        "you can use the chosen benefit a number of times equal to your Proficiency "
        "Bonus, and you regain all expended uses when you finish a Long Rest: Hill's "
        "Tumble (Hill Giant). When you hit a Large or smaller creature with an attack "
        "roll and deal damage to it, you can give that target the Prone condition.",
    )
    # Prone lasts until the target stands up, which no key says: until your next
    # turn, for one that stands on its own. `advantage_against` is for attackers
    # within 5 feet; those farther off have Disadvantage, which no key says either.
    # Its own attacks have Disadvantage only while it does not stand, so that is not
    # claimed.
    DEBUFF_PROFILE = Perturbation(
        advantage_against=True,
        targets="target",
        duration=lambda f: Duration.until_start_of_next_turn_of(f.creature.initiative),
    )
    EXPECTATION = {
        # While the uses last. The foe stands up on its own turn, so only the ally's
        # one attack, with the foe's bonus and dice, has Advantage.
        "dealt": lambda at: (
            (21 - at.target_ac + at.strength + at.proficiency) / 20 * _gain(at)
        ),
    }

    @hook("on_attack_resolved", gate=ID)
    def tumble(self, ctx: AttackResolvedContext) -> R:
        """Gives it to one that is not Prone already."""
        me, target = self.creature, struck(ctx)
        if target is None or not has_use(me):
            return R.SKIPPED
        if SIZE_ORDER[target.size] > SIZE_ORDER[Size.LARGE]:
            return R.SKIPPED
        if target.has_condition(Condition.PRONE):
            return R.SKIPPED
        spend_use(me)
        ctx.apply_effect(target, Prone(target))
        return R.APPLIED


def _gain(at: Any) -> float:
    """What Advantage adds to the ally's attack: h - h * h of its hits, and 39/400
    for 1/20 of its Critical Hits' second dice."""
    hit, dice = (21 - at.target_ac + at.foe_to_hit) / 20, 3.5 * at.foe_dice
    return float((dice + at.foe_flat) * hit * (1 - hit) + dice * 19 / 400)
